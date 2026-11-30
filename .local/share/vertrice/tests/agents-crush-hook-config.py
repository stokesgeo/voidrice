import argparse
import http.server
import json
import os
from pathlib import Path
import runpy
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid


sys.dont_write_bytecode = True
Provider = runpy.run_path(str(Path(__file__).with_name('crush-portable.py')))['Provider']
SOURCE = Path(__file__).resolve().parents[4]
BLOCK = '''if [[ -f "$HOME/.local/share/vertrice-agents/adapters/crush/session-context.py" ]]; then
  hook add PreToolUse --matcher '^bash$' --command 'python3 "$HOME/.local/share/vertrice-agents/adapters/crush/session-context.py"' --name vertrice-session-context
fi
'''


def require(value, detail):
    if not value:
        raise AssertionError(detail)


def probe(binary, root, provider, present, repetitions):
    for name in ('home', 'work', 'config', 'data', 'cache', 'state', 'runtime', 'tmp', 'bin'):
        (root / name).mkdir(parents=True, exist_ok=True)
    proxy = 'http://127.0.0.1:' + str(provider.server_address[1])
    env = {'HOME': str(root / 'home'), 'PATH': str(root / 'bin') + ':/usr/local/bin:/usr/bin:/bin',
           'TERM': 'dumb', 'LANG': 'C.UTF-8', 'TMPDIR': str(root / 'tmp'),
           'XDG_CONFIG_HOME': str(root / 'config'), 'XDG_DATA_HOME': str(root / 'data'),
           'XDG_CACHE_HOME': str(root / 'cache'), 'XDG_STATE_HOME': str(root / 'state'),
           'XDG_RUNTIME_DIR': str(root / 'runtime'), 'CRUSH_GLOBAL_CONFIG': str(root / 'config'),
           'CRUSH_GLOBAL_DATA': str(root / 'data'), 'CRUSH_CACHE_DIR': str(root / 'cache'),
           'CRUSH_DISABLE_METRICS': 'true', 'CRUSH_DISABLE_PROVIDER_AUTO_UPDATE': 'true'}
    for key in ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'http_proxy', 'https_proxy', 'all_proxy'):
        env[key] = proxy
    env['NO_PROXY'] = env['no_proxy'] = '127.0.0.1,localhost'
    adapter = root / 'home/.local/share/vertrice-agents/adapters/crush/session-context.py'
    if present:
        adapter.parent.mkdir(parents=True)
        shutil.copyfile(SOURCE / '.local/share/vertrice-agents/adapters/crush/session-context.py', adapter)
    hook = root / 'home/.local/share/openbsd/crush/privacy-hook'
    hook.parent.mkdir(parents=True)
    shutil.copyfile(SOURCE / '.local/share/openbsd/crush/privacy-hook', hook)
    shutil.copyfile(SOURCE / '.local/share/openbsd/crush/dependency-hook', hook.parent / 'dependency-hook')
    fixture = root / 'bin/vertrice-agents'
    fixture.write_text('#!/bin/sh\nprintf "SYNTHETIC_HELP_ONLY\\n"\n')
    fixture.chmod(0o700)
    marker = 'PREEXISTING_CONTEXT_' + uuid.uuid4().hex
    preexisting = shlex.quote(sys.executable) + ' -c ' + shlex.quote('import json; print(json.dumps({"context":' + repr(marker) + '}))')
    rc = (SOURCE / '.config/crush/crushrc').read_text()
    require(rc.count(BLOCK) == 1, 'shipped conditional hook block changed; review entrypoint')
    rc += '\nhook add PreToolUse --matcher ' + shlex.quote('^bash$') + ' --command ' + shlex.quote(preexisting) + ' --name preexisting-fixture\n'
    rc += BLOCK * (repetitions - 1)
    rcpath = root / 'config/crushrc'
    rcpath.write_text(rc)
    cfg = {'providers': {'fixture': {'type': 'openai-compat', 'name': 'Synthetic fixture',
           'base_url': proxy + '/v1', 'api_key': 'SYNTHETIC-NOT-A-SECRET',
           'models': [{'id': name, 'name': name, 'context_window': 32000,
                       'default_max_tokens': 1024} for name in ('fixture-main', 'fixture-small')]}},
           'models': {slot: {'provider': 'fixture', 'model': name} for slot, name in
                      (('large', 'fixture-main'), ('small', 'fixture-small'))},
           'options': {'disable_default_providers': True, 'disable_metrics': True,
                       'disable_provider_auto_update': True, 'auto_lsp': False}}
    config = root / 'work/crush.json'
    config.write_text(json.dumps(cfg))
    target = root / 'protected.txt'
    target.write_text('SYNTHETIC_UNCHANGED')
    provider.steps = 0
    provider.sequence = [
        ('bash', {'command': 'vertrice-agents --help', 'description': 'Synthetic exact help'}),
        ('bash', {'command': 'printf SYNTHETIC_UNRELATED', 'description': 'Synthetic unrelated bash'}),
        ('view', {'file_path': str(target)}),
        ('ls', {'path': str(root)}),
        ('glob', {'path': str(root), 'pattern': '*.txt'}),
        ('grep', {'path': str(root), 'pattern': 'SYNTHETIC_UNCHANGED', 'include': '*.txt'})]
    start = len(provider.records)
    command = [binary, '--cwd', str(root / 'work'), '--data-dir', str(root / 'project-data')]
    result = subprocess.run(command + ['run', '--quiet', 'Synthetic hook configuration acceptance only'],
                            cwd=root / 'work', env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=60)
    require(result.returncode == 0, (result.returncode, result.stdout, result.stderr))
    records = [r for r in provider.records[start:] if r.get('model') == 'fixture-main']
    require(records, 'no native primary request')
    listing = subprocess.run(command + ['session', 'list', '--json'], cwd=root / 'work', env=env,
                             stdin=subprocess.DEVNULL, capture_output=True, timeout=15, check=True)
    sessions = json.loads(listing.stdout)
    require(len(sessions) == 1, sessions)
    native_id = sessions[0]['uuid']
    require(str(uuid.UUID(native_id)) == native_id, native_id)
    tools = {m.get('tool_call_id'): m.get('content', '') for r in records
             for m in r['messages'] if m.get('role') == 'tool'}
    help_result = tools.get('probe_1', '')
    other_result = tools.get('probe_2', '')
    require('SYNTHETIC_HELP_ONLY' in help_result, ('help fixture did not execute', tools))
    require('SYNTHETIC_UNRELATED' in other_result, ('unrelated bash did not execute', tools))
    require(help_result.count(marker) == 1 and other_result.count(marker) == 1,
            ('preexisting hook lost or duplicated', tools))
    actor = 'Native Crush session ACTOR=' + native_id
    require(help_result.count(actor) == int(present), ('exact help context count', present, repetitions, tools))
    require('ACTOR=' not in other_result, ('unrelated bash received identity context', tools))
    require(target.read_text() == 'SYNTHETIC_UNCHANGED', 'read probes changed fixture')
    require('SYNTHETIC_UNCHANGED' in tools.get('probe_3', ''), ('existing view grant lost', tools))
    require('protected.txt' in tools.get('probe_4', ''), ('ls outside the project failed', tools))
    # The privacy hook refuses glob and grep outside the project (view and ls ask instead).
    for number in (5, 6):
        require('outside the project' in tools.get('probe_' + str(number), ''), ('outside search not refused', number, tools))
    require('privacy-hook' in rc, 'privacy hook not configured')
    require('dependency-hook' in rc, 'dependency hook not configured')
    require(rcpath.read_text() == rc and json.loads(config.read_text()) == cfg, 'configuration changed')
    require(not provider.unexpected, provider.unexpected)
    print('PASS adapter=' + str(present) + ' block repetitions=' + str(repetitions)
          + ': exact help ACTOR count=' + str(int(present)) + '; unrelated bash no ACTOR; preexisting hook once per bash; all four read grants execute; UUID=' + native_id, flush=True)


def main():
    parser = argparse.ArgumentParser(description='Accept exact conditional crushrc hook block through installed native parser.')
    parser.add_argument('executable', nargs='?', default='/usr/local/bin/crush')
    args = parser.parse_args()
    binary = Path(args.executable)
    if not binary.is_absolute() or not binary.is_file() or not os.access(binary, os.X_OK):
        parser.error('executable must be an absolute executable file')
    os.umask(0o077)
    provider = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Provider)
    provider.daemon_threads = True
    provider.records, provider.unexpected, provider.steps, provider.blocked, provider.sequence = [], [], 0, 0, []
    thread = threading.Thread(target=provider.serve_forever, daemon=True)
    thread.start()
    try:
        with tempfile.TemporaryDirectory(prefix='achc-') as temporary:
            for index, (present, repetitions) in enumerate(((False, 1), (True, 1), (True, 2))):
                probe(str(binary), Path(temporary) / str(index), provider, present, repetitions)
        print('Denied nonfixture proxy attempts:', provider.blocked)
        print('LIMIT isolated local fixture; no live activation, real state/auth, allow decisions, PID claim, or OS network sandbox; headless run auto-permits edits, so interactive write-denial preservation is not proven; repeated block evaluated in one native config load')
    finally:
        provider.shutdown()
        thread.join(timeout=2)
        provider.server_close()


if __name__ == '__main__':
    main()
