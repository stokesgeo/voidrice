"""crush-agents.py CRUSH: real Crush, in a throwaway home, against a loopback
provider, finds the owner's instructions and skills the way crushrc names
them: ~/.config/crush/CRUSH.md, ~/.config/AGENTS.md and ~/.agents/AGENTS.md,
each once and only when present, and the skills in ~/.agents/skills (named in
the prompt, read by the view tool, not pasted in whole). No real provider,
credentials or network."""
import http.server
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid

sys.dont_write_bytecode = True
from fixtures.crush_provider import Provider  # noqa: E402

SOURCE = Path(__file__).resolve().parents[4]


def require(value, detail):
    if not value:
        raise AssertionError(detail)


def probe(binary, root, server, present):
    home = root / 'home'
    work = home / 'workspace'
    for directory in (work, home / '.config/crush', home / '.agents',
                      home / '.local/share', home / '.cache', home / '.local/state',
                      root / 'runtime', root / 'tmp'):
        directory.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SOURCE / '.config/crush/crushrc', home / '.config/crush/crushrc')
    paths = {'native': home / '.config/crush/CRUSH.md',
             'config': home / '.config/AGENTS.md', 'shared': home / '.agents/AGENTS.md'}
    markers = {name: 'SYNTHETIC_' + name.upper() + '_' + uuid.uuid4().hex for name in paths}
    for name in present:
        paths[name].write_text(markers[name] + '\n')
    skill = home / '.agents/skills/sentinel/SKILL.md'
    skill.parent.mkdir(parents=True)
    description = 'Synthetic shared skill sentinel ' + uuid.uuid4().hex
    body = 'SYNTHETIC_SKILL_BODY_' + uuid.uuid4().hex
    skill.write_text('---\nname: sentinel\ndescription: ' + description + '\n---\n\n' + body + '\n')
    proxy = 'http://127.0.0.1:' + str(server.server_address[1])
    cfg = {'providers': {'fixture': {'type': 'openai-compat', 'name': 'Synthetic fixture',
           'base_url': proxy + '/v1', 'api_key': 'SYNTHETIC-NOT-A-SECRET',
           'models': [{'id': name, 'name': name, 'context_window': 32000,
                       'default_max_tokens': 1024} for name in ('fixture-main', 'fixture-small')]}},
           'models': {slot: {'provider': 'fixture', 'model': name} for slot, name in
                      (('large', 'fixture-main'), ('small', 'fixture-small'))},
           'options': {'disable_default_providers': True, 'disable_metrics': True,
                       'disable_provider_auto_update': True, 'auto_lsp': False}}
    (work / 'crush.json').write_text(json.dumps(cfg))
    # CRUSH_SKILLS_DIR is left unset: Crush must find ~/.agents/skills itself.
    env = {'HOME': str(home), 'PATH': '/usr/local/bin:/usr/bin:/bin',
           'TERM': 'dumb', 'LANG': 'C.UTF-8', 'TMPDIR': str(root / 'tmp'),
           'XDG_CONFIG_HOME': str(home / '.config'), 'XDG_DATA_HOME': str(home / '.local/share'),
           'XDG_CACHE_HOME': str(home / '.cache'), 'XDG_STATE_HOME': str(home / '.local/state'),
           'XDG_RUNTIME_DIR': str(root / 'runtime'),
           'CRUSH_GLOBAL_CONFIG': str(home / '.config/crush'),
           'CRUSH_GLOBAL_DATA': str(home / '.local/share/crush'),
           'CRUSH_CACHE_DIR': str(home / '.cache/crush'),
           'CRUSH_DISABLE_METRICS': 'true', 'CRUSH_DISABLE_PROVIDER_AUTO_UPDATE': 'true'}
    for key in ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'http_proxy', 'https_proxy', 'all_proxy'):
        env[key] = proxy
    env['NO_PROXY'] = env['no_proxy'] = '127.0.0.1,localhost'
    start = len(server.records)
    server.steps, server.sequence = 0, [('view', {'file_path': str(skill)})]
    result = subprocess.run([binary, '--cwd', str(work), '--data-dir', str(root / 'project-data'),
                             'run', 'Read the sentinel skill, then finish.'],
                            cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    output = (result.stdout + result.stderr).decode(errors='replace')
    require(result.returncode == 0, ('Crush failed', result.returncode, output[-5000:]))
    primary = [record for record in server.records[start:] if record.get('model') == 'fixture-main']
    require(primary, ('no primary provider request', output[-5000:]))
    for record in primary:
        messages = json.dumps(record['messages'])
        for name, marker in markers.items():
            expected = int(name in present)
            require(messages.count(marker) == expected,
                    (sorted(present), name, 'expected marker count', expected, 'got', messages.count(marker)))
    first = json.dumps(primary[0]['messages'])
    require(first.count(description) == 1, ('skill advertised', first.count(description), 'times'))
    require(body not in first, 'skill body sent whole rather than read')
    read = [str(message.get('content', '')) for record in primary for message in record['messages']
            if message.get('role') == 'tool' and message.get('tool_call_id') == 'probe_1']
    require(any(body in content for content in read), ('skill not read by view', read))
    require(not server.unexpected, ('unexpected provider paths', server.unexpected))
    missing = {'native', 'config', 'shared'} - set(present)
    print('PASS ' + ('all instruction files' if not missing else 'without ' + ', '.join(sorted(missing)))
          + ': each present once, absent ones not at all; ~/.agents/skills found and read', flush=True)


def main():
    if len(sys.argv) != 2 or not os.path.isabs(sys.argv[1]) or not os.access(sys.argv[1], os.X_OK):
        sys.exit('usage: crush-agents.py /absolute/path/to/crush')
    os.umask(0o077)
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Provider)
    server.daemon_threads = True
    server.records, server.unexpected, server.steps, server.blocked, server.sequence = [], [], 0, 0, []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with tempfile.TemporaryDirectory(prefix='crush-agents-') as temporary:
            for index, present in enumerate((('native', 'config', 'shared'), ('native', 'config'), ('shared',))):
                probe(sys.argv[1], Path(temporary) / str(index), server, present)
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()


if __name__ == '__main__':
    main()
