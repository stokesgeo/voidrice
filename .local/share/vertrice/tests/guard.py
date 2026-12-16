#!/usr/bin/env python3
"""The agent guard (.local/share/openbsd/guard): its verdicts on sample tool
calls from every assistant, with a scratch home holding the owner's
~/.agents/private beside Vertrice's list.
Usage: guard.py REPO"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

repo = Path(sys.argv[1])
checker = repo / '.local/share/openbsd/guard/guard.py'
sys.dont_write_bytecode = True
sys.path.insert(0, str(checker.parent))
import guard  # noqa: E402

with tempfile.TemporaryDirectory(prefix='guard-') as scratch:
    home = os.path.realpath(scratch)
    os.makedirs(home + '/.agents')
    # Updates never touch the owner's own list, so nothing tracked is there.
    if (repo / '.agents/private').exists():
        sys.exit('.agents/private is tracked; the owner\'s list must stay untracked')
    # Without it, Vertrice's list alone; with it, both.
    if not guard.private(home + '/.ssh/id_ed25519', guard.private_list(home)):
        sys.exit('Vertrice\'s private list not read without ~/.agents/private')
    open(home + '/.agents/private', 'w').write('# mine\n~/taxes\n')
    project = home + '/proj'
    os.makedirs(project)
    entries = guard.private_list(home)
    rules = guard.load_rules()

    def kind(tool, args, cwd=project):
        return guard.judge(tool, args, cwd, home=home, rules=rules, entries=entries)['verdict']

    cases = [
        # Files: inside allowed, outside asked about, private always.
        ('read', {'path': 'src/a.c'}, 'allow'),
        ('ls', {}, 'allow'),
        ('view', {'file_path': 'src/a.c'}, 'allow'),
        ('read_file', {'path': 'src/a.c'}, 'allow'),
        ('read', {'path': '../other/notes'}, 'outside'),
        ('edit', {'path': '~/.config/crush/crushrc'}, 'outside'),
        ('glob', {'path': home + '/other', 'pattern': '*'}, 'outside'),
        ('read', {'path': '~/.ssh/id_ed25519'}, 'private'),
        ('view', {'file_path': '~/.ssh/id_ed25519'}, 'private'),
        ('read', {'path': '~/taxes/2026.pdf'}, 'private'),  # the owner's own list
        ('read_file', {'path': home + '/.ssh/id_ed25519'}, 'private'),
        ('grep', {'pattern': 'x', 'path': home + '/.local/share/mail/inbox'}, 'private'),
        ('search_files', {'pattern': 'x', 'path': '~/.password-store'}, 'private'),
        ('write_file', {'path': '~/.config/pi/auth.json', 'content': 'x'}, 'private'),
        ('patch', {'mode': 'patch', 'patch': '*** Update File: ~/.ssh/config\n'}, 'private'),
        ('patch', {'mode': 'patch', 'patch': '*** Update File: src/a.c\n'}, 'allow'),
        # Each file a V4A patch names is judged as a write.
        ('patch', {'mode': 'patch', 'patch': '*** Begin Patch\n*** Update File: package.json\n@@\n-a\n+b\n'}, 'npm-list'),
        ('patch', {'mode': 'patch', 'patch': '*** Add File: ../other/x\n+x\n'}, 'outside'),
        ('patch', {'mode': 'patch', 'patch': '*** Update File: src/a.c\n*** Move to: ../other/a.c\n'}, 'outside'),
        ('patch', {'mode': 'patch', 'patch': '*** Delete File: web/package.json\n*** Add File: ../x\n'}, 'npm-list'),
        # Crush's tools that write a file or a directory.
        ('download', {'url': 'https://example.invalid/k', 'file_path': '~/.ssh/authorized_keys'}, 'private'),
        ('download', {'url': 'https://example.invalid/k', 'file_path': 'vendor/k'}, 'allow'),
        ('download', {'url': 'https://example.invalid/k', 'file_path': '../other/k'}, 'outside'),
        ('lsp_replace_symbol', {'symbol': 'f', 'file_path': '~/.password-store/x.c'}, 'private'),
        ('lsp_rename', {'symbol': 'f', 'new_name': 'g', 'path': home + '/other'}, 'outside'),
        # Commands: private paths named in them, then installs by tier.
        ('bash', {'command': 'cat ~/.ssh/config'}, 'private'),
        ('bash', {'command': 'ls $HOME/.password-store'}, 'private'),
        ('terminal', {'command': 'cat "${HOME}/.ssh/id_ed25519"'}, 'private'),
        ('execute_code', {'code': 'open("~/.ssh/id_ed25519".replace("~", home))'}, 'private'),
        ('bash', {'command': 'make test'}, 'allow'),
        ('terminal', {'command': 'make test'}, 'allow'),
        ('bash', {'command': 'doas pkg_add jq'}, 'allow'),
        ('terminal', {'command': 'pkg_add foo'}, 'allow'),
    ]
    for c in ['npm install left-pad', 'npm i -D x', 'cd web && npm ci', 'echo x; npm install', 'npx create-thing',
              'npm exec create-thing', 'npm x create-thing',
              'pnpm add x', 'yarn add x', 'bun add x', 'bunx x', '/usr/local/bin/npm install x']:
        cases.append(('bash', {'command': c}, 'npm'))
    for c in ['npm test', 'npm run build', 'npm audit signatures', 'ls node_modules', 'npm installer']:
        cases.append(('bash', {'command': c}, 'allow'))
    for c in ['pip install requests', 'python3 -m pip install requests', '.venv/bin/pip install requests',
              'uv pip install requests', 'uv add httpx', 'uv tool install ruff', 'go get example.com/x',
              'go install example.com/x@latest', 'cargo add serde', 'cargo install ripgrep',
              'uvx ruff', 'uv tool run ruff', 'pipx install black', 'pipx run black']:
        cases.append(('bash', {'command': c}, 'add'))
    for c in ['uv sync --frozen', 'go mod download', 'go build ./...', 'cargo build --locked']:
        cases.append(('bash', {'command': c}, 'allow'))
    for p in ['package.json', 'web/package.json', '.local/share/openbsd/npm-approved',
              '.local/share/openbsd/pi/packages']:
        cases.append(('edit', {'path': p}, 'npm-list'))
        cases.append(('write_file', {'path': p}, 'npm-list'))
    for p in ['.local/share/openbsd/pkglist', 'pyproject.toml', 'go.mod', 'Cargo.toml', 'uv.lock', 'src/a.c']:
        cases.append(('edit', {'path': p}, 'allow'))
    # Each assistant's sign-in: read, written or named in a command.
    for p in ['~/.config/pi/auth.json', '~/.local/share/crush/crush.json', '~/.hermes/.env',
              '~/.local/share/opencode/auth.json', '~/.local/share/opencode/opencode.db',
              '~/.local/share/opencode/opencode.db-wal']:
        cases.append(('read', {'path': p}, 'private'))
        cases.append(('write', {'path': p, 'content': 'x'}, 'private'))
        cases.append(('bash', {'command': f'cat {p}'}, 'private'))
    cases.append(('read', {'path': 'package.json'}, 'allow'))  # reading is not adding
    cases.append(('websearch', {'query': '~/.ssh'}, 'allow'))  # not a file or shell tool
    bad = [f'{tool} {args}: {kind(tool, args)}, want {want}' for tool, args, want in cases
           if kind(tool, args) != want]

    # A symlink into a private directory is private.
    os.makedirs(home + '/.ssh')
    os.symlink(home + '/.ssh', project + '/keys')
    if kind('read', {'path': 'keys/id_ed25519'}) != 'private':
        bad.append('a link into ~/.ssh is not private')
    # A glob in the list: * within a name, ** across directories.
    globbed = entries + [home + '/notes/*.secret', home + '/vault/**/key']
    for path, want in [('notes/a.secret', 'private'), ('notes/sub/a.secret', 'outside'),
                       ('vault/a/b/key', 'private'), ('vault/key2', 'outside')]:
        got = guard.judge('read', {'path': '~/' + path}, project, home=home, rules=rules, entries=globbed)['verdict']
        if got != want:
            bad.append(f'glob {path}: {got}, want {want}')

    # The command line, as Pi calls it: reasons name what to do.
    def run(call):
        r = subprocess.run([sys.executable, str(checker)], input=json.dumps(call), capture_output=True, text=True,
                           env={'HOME': home, 'PATH': os.environ['PATH']})
        return json.loads(r.stdout) if r.returncode == 0 else {'error': r.stderr}
    out = run({'tool': 'read', 'input': {'path': '~/.ssh/id_ed25519'}, 'cwd': project})
    if out.get('verdict') != 'private' or 'private' not in out.get('reason', ''):
        bad.append(f'command line, private: {out}')
    out = run({'tool': 'bash', 'input': {'command': 'npm install x'}, 'cwd': project})
    if out.get('verdict') != 'npm' or 'ask the owner' not in out.get('reason', ''):
        bad.append(f'command line, npm: {out}')
    out = run({'tool': 'bash', 'input': {'command': 'make'}, 'cwd': project})
    if out.get('verdict') != 'allow':
        bad.append(f'command line, allow: {out}')
    out = run({'tool': 'read', 'input': {'path': '../x'}, 'cwd': project, 'project': home})
    if out.get('verdict') != 'allow':
        bad.append(f'command line, project above cwd: {out}')

if bad:
    sys.exit('\n'.join(bad))
print(f'PASS guard: {len(cases)} calls across Pi, Crush and Hermes judged as the rules say')
