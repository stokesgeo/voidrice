import argparse
import http.server
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import threading
import uuid


sys.dont_write_bytecode = True
Provider = runpy.run_path(str(Path(__file__).with_name('crush-portable.py')))['Provider']


def require(value, detail):
    if not value:
        raise AssertionError(detail)


def probe(binary, root, server):
    home = root / 'home'
    work = home / 'workspace'
    for directory in (work, home / '.config/crush', home / '.local/share',
                      home / '.cache', home / '.local/state', root / 'runtime', root / 'tmp'):
        directory.mkdir(parents=True, exist_ok=True)
    skill = home / '.agents/skills/continuity-sentinel/SKILL.md'
    skill.parent.mkdir(parents=True)
    description = 'Synthetic shared discovery sentinel ' + uuid.uuid4().hex
    body = 'SYNTHETIC_SKILL_BODY_' + uuid.uuid4().hex
    skill.write_text('---\nname: continuity-sentinel\ndescription: ' + description
                     + '\n---\n\n' + body + '\n')
    first = 'SYNTHETIC_FIRST_TURN_' + uuid.uuid4().hex
    second = 'SYNTHETIC_RESUMED_TURN_' + uuid.uuid4().hex
    proxy = 'http://127.0.0.1:' + str(server.server_address[1])
    cfg = {'providers': {'fixture': {'type': 'openai-compat', 'name': 'Synthetic fixture',
           'base_url': proxy + '/v1', 'api_key': 'SYNTHETIC-NOT-A-SECRET',
           'models': [{'id': name, 'name': name, 'context_window': 32000,
                       'default_max_tokens': 1024} for name in ('fixture-main', 'fixture-small')]}},
           'models': {slot: {'provider': 'fixture', 'model': name} for slot, name in
                      (('large', 'fixture-main'), ('small', 'fixture-small'))},
           'options': {'disable_default_providers': True, 'disable_metrics': True,
                       'disable_provider_auto_update': True, 'auto_lsp': False}}
    config = work / 'crush.json'
    config.write_text(json.dumps(cfg))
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
    command = [binary, '--cwd', str(work), '--data-dir', str(root / 'project-data')]

    def run(*args):
        result = subprocess.run(command + list(args), cwd=work, env=env,
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        output = (result.stdout + result.stderr).decode(errors='replace')
        require(result.returncode == 0, (args, result.returncode, output[-6000:]))
        return result.stdout.decode()

    print(run('--version').strip(), flush=True)
    server.sequence = [('view', {'file_path': str(skill)})]
    run('run', first + ' Read the shared continuity-sentinel skill then finish.')
    primary = [record for record in server.records if record.get('model') == 'fixture-main']
    require(primary, 'no primary provider request')
    initial = json.dumps(primary[0]['messages'])
    require(initial.count(description) == 1, ('shared skill advertisement count', initial.count(description), initial))
    require(body not in initial, 'skill body was eagerly included rather than tool-read')
    results = [message for record in primary for message in record['messages']
               if message.get('role') == 'tool' and message.get('tool_call_id') == 'probe_1']
    require(any(body in str(message.get('content', '')) for message in results),
            ('shared skill body not read', results))
    print('PASS shared HOME/.agents/skills sentinel advertised exactly once; view returned body; CRUSH_SKILLS_DIR unset', flush=True)
    listed = json.loads(run('session', 'list', '--json'))
    databases = list((root / 'project-data').rglob('*.db'))
    require(len(databases) == 1, ('native databases', databases))
    with sqlite3.connect('file:' + str(databases[0]) + '?mode=ro', uri=True) as database:
        database.row_factory = sqlite3.Row
        sessions = [dict(row) for row in database.execute('SELECT * FROM sessions')]
    require(len(sessions) == 1, ('expected one native session', sessions))
    native_id = sessions[0]['id']
    require(str(uuid.UUID(native_id)) == native_id, ('native session is not UUID', native_id))
    shown = json.loads(run('session', 'show', native_id, '--json'))
    require(len(listed) == 1 and listed[0]['uuid'] == native_id, ('list UUID mismatch', listed, native_id))
    short_id = listed[0]['id']
    require(short_id != native_id and len(short_id) == 16
            and all(character in '0123456789abcdef' for character in short_id),
            ('expected separate native short hash', short_id))
    require(shown['meta']['uuid'] == native_id and shown['meta']['id'] == short_id,
            ('show identity mismatch', shown['meta']))
    require(len(shown['messages']) == 4, ('initial native message count', len(shown['messages'])))
    print('PASS session list/show --json distinguish UUID ' + native_id + ' from short hash ' + short_id, flush=True)
    start = len(server.records)
    run('run', '--session', native_id, second)
    resumed = [record for record in server.records[start:] if record.get('model') == 'fixture-main']
    require(resumed, 'no resumed primary request')
    messages = resumed[0]['messages']
    require(any(m.get('role') == 'user' and first in str(m.get('content', '')) for m in messages),
            'resumed request missing original user marker')
    require(any(m.get('role') == 'user' and second in str(m.get('content', '')) for m in messages),
            'resumed request missing second user marker')
    require(any(m.get('role') == 'tool' and body in str(m.get('content', '')) for m in messages),
            'resumed request missing original tool result')
    require(any(m.get('role') == 'assistant' and 'FIXTURE_COMPLETE' in str(m.get('content', '')) for m in messages),
            'resumed request missing prior assistant response')
    with sqlite3.connect('file:' + str(databases[0]) + '?mode=ro', uri=True) as database:
        ids = [row[0] for row in database.execute('SELECT id FROM sessions')]
    require(ids == [native_id], ('resume created a different session', ids, native_id))
    after = json.loads(run('session', 'show', native_id, '--json'))
    require(after['meta']['uuid'] == native_id and after['meta']['id'] == short_id,
            ('resumed native identity mismatch', after['meta']))
    require(len(after['messages']) == 6 and after['messages'][:4] == shown['messages'],
            'native show did not retain the exact original four message objects and append two turns')
    require(second in json.dumps(after['messages'][4]), 'native show missing resumed marker')
    print('PASS native show retained four original message objects unchanged and appended two messages', flush=True)
    require(json.loads(config.read_text()) == cfg, 'native run changed fixture configuration')
    require(not server.unexpected, ('unexpected provider paths', server.unexpected))
    print('PASS exact native UUID resume retained the same sole session, user history, assistant completion and skill tool result: ' + native_id, flush=True)


def main():
    parser = argparse.ArgumentParser(description='Isolated installed Crush shared-skill and native UUID resume smoke.')
    parser.add_argument('executable', nargs='?', default='/usr/local/bin/crush')
    args = parser.parse_args()
    binary = Path(args.executable)
    if not binary.is_absolute() or not binary.is_file() or not os.access(binary, os.X_OK):
        parser.error('executable must be an absolute executable path')
    os.umask(0o077)
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Provider)
    server.daemon_threads = True
    server.records, server.unexpected, server.steps, server.blocked, server.sequence = [], [], 0, 0, []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with tempfile.TemporaryDirectory(prefix='agents-crush-continuity-') as temporary:
            probe(str(binary), Path(temporary), server)
        print('Intercepted and denied nonfixture proxy attempts:', server.blocked)
        print('LIMIT synthetic local provider only; no real state/auth, allow decisions, external service, OS network sandbox, or transcript export/import tested')
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()


if __name__ == '__main__':
    main()
