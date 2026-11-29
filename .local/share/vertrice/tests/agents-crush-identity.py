import argparse
import http.server
import json
import os
from pathlib import Path
import runpy
import shlex
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid


sys.dont_write_bytecode = True
Provider = runpy.run_path(str(Path(__file__).with_name('crush-portable.py')))['Provider']


def interrupt(signum, frame):
    for name in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(name, signal.SIG_IGN)
    raise SystemExit(128 + signum)


def stop(process):
    if process.poll() is None:
        try:
            process.terminate()
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=.2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=.2)


def probe(binary, root, provider):
    for name in ('home', 'work', 'config', 'data', 'cache', 'state', 'runtime', 'tmp', 'bin', 'skills'):
        (root / name).mkdir()
    proxy = 'http://127.0.0.1:' + str(provider.server_address[1])
    env = {'HOME': str(root / 'home'), 'PATH': str(root / 'bin') + ':/usr/local/bin:/usr/bin:/bin',
           'TERM': 'dumb', 'LANG': 'C.UTF-8', 'TMPDIR': str(root / 'tmp'),
           'XDG_CONFIG_HOME': str(root / 'config'), 'XDG_DATA_HOME': str(root / 'data'),
           'XDG_CACHE_HOME': str(root / 'cache'), 'XDG_STATE_HOME': str(root / 'state'),
           'XDG_RUNTIME_DIR': str(root / 'runtime'), 'CRUSH_GLOBAL_CONFIG': str(root / 'config'),
           'CRUSH_GLOBAL_DATA': str(root / 'data'), 'CRUSH_CACHE_DIR': str(root / 'cache'),
           'CRUSH_SKILLS_DIR': str(root / 'skills'), 'CRUSH_DISABLE_METRICS': 'true',
           'CRUSH_DISABLE_PROVIDER_AUTO_UPDATE': 'true', 'CRUSH_CLIENT_SERVER': '1',
           'VERTRICE_CLIENT_PID': 'SERVER_ONLY'}
    for key in ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY', 'http_proxy', 'https_proxy', 'all_proxy'):
        env[key] = proxy
    env['NO_PROXY'] = env['no_proxy'] = '127.0.0.1,localhost'
    capture = root / 'hooks.jsonl'
    hook = ('import json,os,sys; p=json.load(sys.stdin); '
            'r={"session_id":p["session_id"],"env_uuid":os.getenv("CRUSH_SESSION_ID"),'
            '"pid_marker":os.getenv("VERTRICE_CLIENT_PID"),"pid":os.getpid(),"ppid":os.getppid()}; '
            'ok=p.get("tool_input",{}).get("command")=="vertrice-agents --help"; '
            'f=open(' + repr(str(capture)) + ',"a"); f.write(json.dumps(r)+"\\n"); f.close(); '
            'print(json.dumps({"context":"IDENTITY_UUID="+p["session_id"]} if ok else {}))')
    hook_command = shlex.quote(sys.executable) + ' -c ' + shlex.quote(hook)
    adapter = Path(__file__).resolve().parents[4] / '.local/share/vertrice-agents/adapters/crush/session-context.py'
    adapter_command = shlex.quote(sys.executable) + ' ' + shlex.quote(str(adapter))
    fixture = root / 'bin/vertrice-agents'
    fixture.write_text('#!' + sys.executable + '\nimport json,os\nprint(json.dumps({"pid_marker":os.getenv("VERTRICE_CLIENT_PID"),"uuid":os.getenv("CRUSH_SESSION_ID"),"pid":os.getpid(),"ppid":os.getppid()}))\n')
    fixture.chmod(0o700)
    cfg = {'providers': {'fixture': {'type': 'openai-compat', 'name': 'Synthetic fixture',
           'base_url': proxy + '/v1', 'api_key': 'SYNTHETIC-NOT-A-SECRET',
           'models': [{'id': name, 'name': name, 'context_window': 32000,
                       'default_max_tokens': 1024} for name in ('fixture-main', 'fixture-small')]}},
           'models': {slot: {'provider': 'fixture', 'model': name} for slot, name in
                      (('large', 'fixture-main'), ('small', 'fixture-small'))},
           'options': {'disable_default_providers': True, 'disable_metrics': True,
                       'disable_provider_auto_update': True, 'auto_lsp': False},
           'hooks': {'PreToolUse': [{'matcher': '^bash$', 'command': hook_command},
                                    {'matcher': '^bash$', 'command': adapter_command}]}}
    (root / 'work/crush.json').write_text(json.dumps(cfg))
    address = root / 'runtime/server.sock'
    host = 'unix://' + str(address)
    common = [binary, '--host', host, '--cwd', str(root / 'work'), '--data-dir', str(root / 'project-data')]
    with (root / 'server.log').open('wb') as log:
        server = subprocess.Popen(common + ['server'], cwd=root / 'work', env=env,
                                  stdin=subprocess.DEVNULL, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 15
            while True:
                if server.poll() is not None:
                    raise AssertionError(('server exited', (root / 'server.log').read_text()))
                try:
                    with socket.socket(socket.AF_UNIX) as connection:
                        connection.connect(str(address))
                    break
                except OSError:
                    if time.monotonic() > deadline:
                        raise AssertionError(('server readiness timeout', (root / 'server.log').read_text()))
                    time.sleep(.1)
            results = []
            for index in range(2):
                provider.steps = 0
                provider.sequence = [('bash', {'command': 'vertrice-agents --help',
                                              'description': 'Synthetic identity capture'})]
                start = len(provider.records)
                command = common + ['run', '--quiet', 'Synthetic identity qualification only']
                client = subprocess.Popen(['/bin/sh', '-c', 'export VERTRICE_CLIENT_PID=$$; exec "$@"',
                                           'fixture-client'] + command,
                                          cwd=root / 'work', env=env, stdin=subprocess.DEVNULL,
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                try:
                    out, err = client.communicate(timeout=40)
                    assert client.returncode == 0, (client.returncode, out, err)
                finally:
                    stop(client)
                records = provider.records[start:]
                tools = [message for record in records for message in record['messages']
                         if message.get('role') == 'tool']
                assert tools, records
                text = json.dumps(tools)
                hooks = [json.loads(line) for line in capture.read_text().splitlines()]
                native = hooks[-1]
                uuid.UUID(native['session_id'])
                assert native['session_id'] == native['env_uuid'], native
                assert 'IDENTITY_UUID=' + native['session_id'] in json.dumps(records), records
                assert 'Native Crush session ACTOR=' + native['session_id'] in text, text
                assert 'PID ownership is unchecked' in text, text
                bash = json.loads(tools[-1]['content'].splitlines()[0])
                assert bash['pid_marker'] == 'SERVER_ONLY', (client.pid, bash)
                assert bash['uuid'] is None, bash
                assert native['pid_marker'] == 'SERVER_ONLY', native
                assert native['ppid'] == server.pid, (server.pid, native)
                results.append({'client_pid': client.pid, 'server_pid': server.pid,
                                'hook': native, 'bash_tool_results': tools})
            assert results[0]['client_pid'] != results[1]['client_pid']
            assert results[0]['hook']['session_id'] != results[1]['hook']['session_id']
            assert not provider.unexpected, provider.unexpected
            print(json.dumps({'passed': True, 'results': results,
                              'client_pid_propagated_to_bash': False,
                              'client_pid_propagated_to_hook': False,
                              'limit': 'installed headless clients; no TUI approval test, live state, auth, or OS network sandbox'}, indent=2))
        finally:
            stop(server)


def main():
    parser = argparse.ArgumentParser(description='Qualify client PID propagation through a prestarted isolated Crush server.')
    parser.add_argument('executable', nargs='?', default='/usr/local/bin/crush')
    args = parser.parse_args()
    binary = Path(args.executable)
    if not binary.is_absolute() or not binary.is_file() or not os.access(binary, os.X_OK):
        parser.error('executable must be an absolute executable file')
    os.umask(0o077)
    signal.signal(signal.SIGINT, interrupt)
    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGHUP, interrupt)
    provider = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Provider)
    provider.daemon_threads = True
    provider.records, provider.unexpected, provider.steps, provider.blocked, provider.sequence = [], [], 0, 0, []
    thread = threading.Thread(target=provider.serve_forever, daemon=True)
    thread.start()
    try:
        with tempfile.TemporaryDirectory(prefix='aci-', dir='/tmp') as temporary:
            probe(str(binary), Path(temporary), provider)
    finally:
        provider.shutdown()
        thread.join(timeout=2)
        provider.server_close()


if __name__ == '__main__':
    main()
