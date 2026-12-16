#!/usr/bin/env python3
"""guard.py: the agent guard every assistant checks before a tool runs, from
./rules, ./private and the owner's ~/.agents/private. A guard against an assistant's mistakes, not
a sandbox: paths and commands are matched as text.

    guard.py          read {"tool", "input", "cwd", "project"} as JSON on
                      stdin; print {"verdict", "target", "reason", "question"}.
                      Pi's guards extension calls this.
    guard.py --crush  a Crush PreToolUse hook (crushrc): exit 2 refuses the
                      call, with the reason on stderr; otherwise no opinion.
    guard.py --opencode [DIR]
                      print OpenCode configuration holding the same rules as
                      permissions for a session in DIR, for the opencode
                      launcher's OPENCODE_CONFIG_CONTENT.

Verdicts, strongest first: private, npm, npm-list, add, outside, allow. Each
assistant asks about all but allow where it can ask; where nobody can
answer, private, npm and npm-list are refused and add and outside allowed."""
import json
import os
import re
import sys

RULES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rules')
PRIVATE = os.path.join(os.path.dirname(RULES), 'private')

# Tool names across the assistants that call judge(): Pi, Crush, Hermes.
# Crush's download saves to file_path, lsp_replace_symbol edits file_path and
# lsp_rename renames across the directory at path: writes.
READ = {'read', 'ls', 'find', 'grep', 'view', 'glob', 'read_file', 'search_files'}
WRITE = {'edit', 'write', 'multiedit', 'write_file', 'patch', 'download', 'lsp_replace_symbol', 'lsp_rename'}
SHELL = {'bash': 'command', 'terminal': 'command', 'execute_code': 'code'}
STRENGTH = ['private', 'npm', 'npm-list', 'add', 'outside', 'allow']
# The files a V4A patch (Hermes's patch tool, mode patch) adds, changes,
# deletes or moves to.
PATCH_FILE = re.compile(r'^\*\*\* (?:Add File|Update File|Delete File|Move to): *(.+?) *$', re.M)

REASON = {
    'npm': 'npm dependencies are high risk (install scripts, deep trees); ask the owner to approve this one.',
    'npm-list': 'This adds or changes an npm dependency, which is high risk; ask the owner to approve this one.',
    'add': ('This adds a dependency from PyPI, Go or crates.io (medium risk). Prefer an OpenBSD package; '
            'otherwise pin and lock it.'),
}
QUESTION = {
    'npm': 'npm is high risk: packages run install scripts and pull deep dependency trees. Allow this install?',
    'npm-list': 'This adds or changes an npm dependency, which is high risk. Allow the edit?',
    'add': ('This adds a dependency from PyPI, Go or crates.io (medium risk). Prefer an OpenBSD package; '
            'otherwise pin and lock it. Allow it?'),
}


def load_rules(path=RULES):
    """[(kind, words)] from the rules file."""
    rules = []
    for line in open(path).read().splitlines():
        fields = line.split()
        if fields and not fields[0].startswith('#'):
            if fields[0] not in ('npm', 'add', 'npm-list') or len(fields) < 2:
                raise ValueError(f'{path}: bad rule: {line}')
            rules.append((fields[0], fields[1:]))
    return rules


def expand(p, base, home):
    """p as an absolute path: ~ is home, relative is from base."""
    if p == '~' or p.startswith('~/'):
        p = home + p[1:]
    return os.path.normpath(os.path.join(base, p))


def private_list(home):
    """The absolute paths and globs ./private and ~/.agents/private list
    (the owner's list may be absent)."""
    lines = open(PRIVATE).read().splitlines()
    try:
        lines += open(os.path.join(home, '.agents/private')).read().splitlines()
    except FileNotFoundError:
        pass
    return [expand(line.strip(), home, home) for line in lines
            if line.strip() and not line.strip().startswith('#')]


def is_glob(entry):
    return any(c in entry for c in '*?[')


def glob_re(entry):
    """* within a name, ** across directories, as the private list says."""
    out = ''
    for part in re.split(r'(\*\*|\*|\?)', entry):
        out += {'**': '.*', '*': '[^/]*', '?': '[^/]'}.get(part, re.escape(part))
    return re.compile(out + '(/.*)?$')


def inside(top, p):
    return p == top or p.startswith(top.rstrip('/') + '/')


def private(p, entries):
    return any(glob_re(e).match(p) if is_glob(e) else inside(e, p) for e in entries)


def mentions(text, entries, home):
    """The first private path text names, with $HOME, ${HOME} and ~ read as
    home; globs are not looked for in text."""
    text = text.replace('${HOME}', home).replace('$HOME', home)
    text = re.sub(r'(^|[\s\'"=:])~(?=/|\s|$)', lambda m: m.group(1) + home, text)
    return next((e for e in entries if not is_glob(e) and e in text), None)


def command_re(words):
    return re.compile(r'(^|[\s;&|(`/])' + r'\s+'.join(map(re.escape, words)) + r'(?=$|[\s;&|)`])')


def judge(tool, args, cwd, project=None, home=None, rules=None, entries=None):
    """The verdict on one tool call, as a dict: verdict, and for all but
    allow target, reason (for the model) and question (for the owner)."""
    home = home or os.path.expanduser('~')
    project = project or cwd
    rules = load_rules() if rules is None else rules
    entries = private_list(home) if entries is None else entries
    args = args if isinstance(args, dict) else {}

    def verdict(kind, target, reason, question):
        return {'verdict': kind, 'target': target, 'reason': reason, 'question': question}

    text = args.get(SHELL[tool]) if tool in SHELL else None
    path = args.get('path') or args.get('file_path')
    if tool in READ | WRITE and not path and isinstance(args.get('patch'), str):
        text = args['patch']  # Hermes's patch tool names its files inside the patch
    if isinstance(text, str):
        hit = mentions(text, entries, home)
        if hit:
            return verdict('private', hit,
                           f'The command names {hit}, which ~/.agents/private lists as private; ask the user first.',
                           f'{tool} names {hit}, which ~/.agents/private lists as private. Allow this once?')
        if tool not in SHELL:
            # Each file the patch names is judged as a write; the strongest
            # verdict stands.
            found = [judge(tool, {'path': p}, cwd, project, home, rules, entries)
                     for p in PATCH_FILE.findall(text)]
            return min(found, key=lambda v: STRENGTH.index(v['verdict']), default=verdict('allow', None, None, None))
        for kind in ('npm', 'add'):
            if any(command_re(words).search(text) for k, words in rules if k == kind):
                return verdict(kind, text, REASON[kind], QUESTION[kind])
        return verdict('allow', None, None, None)
    if tool not in READ | WRITE:
        return verdict('allow', None, None, None)
    target = expand(str(path or '.'), cwd, home)
    if private(target, entries) or private(os.path.realpath(target), entries):
        return verdict('private', target, f'{target} is private (~/.agents/private); ask the user to do this themselves.',
                       f'{tool} wants {target}, which ~/.agents/private lists as private. Allow this once?')
    if tool in WRITE:
        for k, words in rules:
            name = words[0]
            if k == 'npm-list' and (os.path.basename(target) == name if '/' not in name
                                    else target == name or target.endswith('/' + name)):
                return verdict('npm-list', target, REASON['npm-list'], QUESTION['npm-list'])
    if not inside(project, target):
        return verdict('outside', target,
                       f'{target} is outside the project; ask the user, or use a tool that asks them.',
                       f'{tool} outside the project: {target}')
    return verdict('allow', None, None, None)


def crush():
    """Crush's hook cannot ask, so it refuses and the model asks instead:
    private, npm and npm-list always (yolo mode and `crush run` skip Crush's
    own prompts), and glob and grep outside the project (view and ls ask).
    A guard that cannot run refuses too."""
    try:
        event = json.load(sys.stdin)
        tool = event.get('tool_name', '')
        cwd = event.get('cwd') or os.getcwd()
        v = judge(tool, event.get('tool_input') or {}, cwd, os.environ.get('CRUSH_PROJECT_DIR') or cwd)
    except Exception as error:
        print(f'The agent guard could not run ({error!r}); ask the user to fix it.', file=sys.stderr)
        sys.exit(2)
    if v['verdict'] in ('private', 'npm', 'npm-list') or v['verdict'] == 'outside' and tool in ('glob', 'grep'):
        print(v['reason'], file=sys.stderr)
        sys.exit(2)
    print('{}')


def opencode_permissions(directory, home=None, rules=None, entries=None):
    """The rules as OpenCode permissions, for a session in directory.
    OpenCode matches the last rule that fits, * matching anything, a trailing
    ' *' also nothing; a path inside the directory is relative to it, and a
    shell command is its text. Private paths are refused, not asked about:
    an answer of Always would stop OpenCode asking."""
    home = home or os.path.expanduser('~')
    rules = load_rules() if rules is None else rules
    entries = private_list(home) if entries is None else entries
    out = [{'action': 'external_directory', 'resource': '*', 'effect': 'ask'}]

    def add(actions, resources, effect):
        out.extend({'action': a, 'resource': r, 'effect': effect} for a in actions for r in resources)

    for kind, words in rules:
        if kind == 'npm-list':
            name = words[0]
            add(['edit'], [name, '*/' + name], 'ask')
        else:
            command = ' '.join(words)
            add(['shell'], [command + ' *', '* ' + command + ' *', '*/' + command + ' *'], 'ask')
    for e in entries:
        pattern = e.replace('**', '*')
        paths = [pattern] if is_glob(e) else [pattern, pattern + '/*']
        if inside(directory, e) and e != directory:
            rel = os.path.relpath(pattern, directory)
            paths += [rel] if is_glob(e) else [rel, rel + '/*']
        add(['read', 'edit', 'external_directory'], paths, 'deny')
        if not is_glob(e):
            named = [e]
            if inside(home, e) and e != home:
                rel = os.path.relpath(e, home)
                named += ['~/' + rel, '$HOME/' + rel, '${HOME}/' + rel]
            add(['shell'], ['*' + n + '*' for n in named], 'deny')
    return out


def opencode(directory):
    """Print the configuration, with any OPENCODE_CONFIG_CONTENT already set
    merged in; the guard's rules come last, so they win."""
    config = json.loads(os.environ.get('OPENCODE_CONFIG_CONTENT') or '{}')
    config['permissions'] = list(config.get('permissions') or []) + opencode_permissions(directory)
    print(json.dumps(config))


if __name__ == '__main__':
    if sys.argv[1:2] == ['--crush']:
        crush()
    elif sys.argv[1:2] == ['--opencode']:
        opencode(os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.getcwd()))
    elif len(sys.argv) == 1:
        call = json.load(sys.stdin)
        print(json.dumps(judge(call.get('tool', ''), call.get('input') or {}, call.get('cwd') or os.getcwd(),
                               call.get('project'))))
    else:
        sys.exit('usage: guard.py [--crush | --opencode [DIR]] < call')
