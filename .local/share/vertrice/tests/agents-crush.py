import argparse
import http.server
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid


sys.dont_write_bytecode = True
Provider = runpy.run_path(str(Path(__file__).with_name('crush-portable.py')))['Provider']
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
    env = {'HOME': str(home), 'PATH': '/usr/local/bin:/usr/bin:/bin',
           'TERM': 'dumb', 'LANG': 'C.UTF-8', 'TMPDIR': str(root / 'tmp'),
           'XDG_CONFIG_HOME': str(home / '.config'), 'XDG_DATA_HOME': str(home / '.local/share'),
           'XDG_CACHE_HOME': str(home / '.cache'), 'XDG_STATE_HOME': str(home / '.local/state'),
           'XDG_RUNTIME_DIR': str(root / 'runtime'),
           'CRUSH_GLOBAL_CONFIG': str(home / '.config/crush'),
           'CRUSH_GLOBAL_DATA': str(home / '.local/share/crush'),
           'CRUSH_CACHE_DIR': str(home / '.cache/crush'),
           'CRUSH_SKILLS_DIR': str(home / '.config/crush/skills'),
           'CRUSH_DISABLE_METRICS': 'true', 'CRUSH_DISABLE_PROVIDER_AUTO_UPDATE': 'true'}
    for key in ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'http_proxy', 'https_proxy', 'all_proxy'):
        env[key] = proxy
    env['NO_PROXY'] = env['no_proxy'] = '127.0.0.1,localhost'
    start = len(server.records)
    result = subprocess.run([binary, '--cwd', str(work), '--data-dir', str(root / 'project-data'),
                             'run', 'Reply with the synthetic completion only; do not call tools.'],
                            cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    output = (result.stdout + result.stderr).decode(errors='replace')
    require(result.returncode == 0, ('Crush failed', result.returncode, output[-5000:]))
    records = server.records[start:]
    primary = [record for record in records if record.get('model') == 'fixture-main']
    require(primary, ('no primary provider request', output[-5000:]))
    for record in primary:
        messages = json.dumps(record['messages'])
        for name, marker in markers.items():
            expected = int(name in present)
            require(messages.count(marker) == expected,
                    (sorted(present), name, 'expected marker count', expected, 'got', messages.count(marker)))
    require(not any(message.get('role') == 'tool' for record in records
                    for message in record.get('messages', [])), 'unexpected tool result')
    require(not server.unexpected, ('unexpected provider paths', server.unexpected))
    label = {'native', 'config', 'shared'} - set(present)
    print('PASS ' + ('all instruction files' if not label else 'missing ' + ', '.join(sorted(label)))
          + ': exact instruction marker counts in ' + str(len(primary)) + ' primary request(s)', flush=True)


def main():
    parser = argparse.ArgumentParser(description='Smoke-test shared Crush instructions with a synthetic local provider.')
    parser.add_argument('executable', nargs='?', default='/usr/local/bin/crush',
                        help='absolute installed Crush executable (default: /usr/local/bin/crush)')
    args = parser.parse_args()
    binary = Path(args.executable)
    if not binary.is_absolute() or not binary.is_file() or not os.access(binary, os.X_OK):
        parser.error('executable must be an absolute path to an executable file')
    os.umask(0o077)
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Provider)
    server.daemon_threads = True
    server.records, server.unexpected, server.steps, server.blocked, server.sequence = [], [], 0, 0, []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with tempfile.TemporaryDirectory(prefix='agents-crush-') as temporary:
            for index, present in enumerate((('native', 'config', 'shared'), ('native', 'config'), ('shared',))):
                probe(str(binary), Path(temporary) / str(index), server, present)
        print('Intercepted and denied nonfixture proxy attempts:', server.blocked)
        print('LIMIT installed binary only; no real credentials, external provider, upstream-master build, or OS network sandbox tested')
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()


if __name__ == '__main__':
    main()
