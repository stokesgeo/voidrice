#!/usr/local/bin/python3
"""Run with a new absolute evidence directory; no existing profile is read."""
import hashlib
import http.server
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading


# The runner's VT_REAL_CRUSH: the system Crush or the packaged generation.
CRUSH = os.environ.get('VT_REAL_CRUSH') or '/usr/local/bin/crush'

def fake_lsp():
    executable = Path(sys.argv[0]).resolve()
    log = executable.parents[3] / 'lsp.jsonl'

    def record(value):
        with log.open('a') as stream:
            stream.write(json.dumps(value) + '\n')

    record({'event': 'start', 'executable': str(executable), 'HOME': os.environ['HOME'],
            'shell_lsp': os.environ.get('VERTRICE_CRUSH_SHELL_LSP'),
            'client_server': os.environ.get('CRUSH_CLIENT_SERVER'),
            'parent': subprocess.check_output(['/bin/ps', '-p', str(os.getppid()),
                                                '-o', 'command='], text=True).strip()})
    while True:
        headers = {}
        while True:
            line = sys.stdin.buffer.readline()
            if not line:
                return
            if line in (b'\r\n', b'\n'):
                break
            key, value = line.decode().split(':', 1)
            headers[key.lower()] = value.strip()
        request = json.loads(sys.stdin.buffer.read(int(headers['content-length'])))
        record({'event': 'request', 'request': request})
        method = request.get('method')
        if method == 'exit':
            return
        if 'id' not in request:
            continue
        result = None
        if method == 'initialize':
            result = {'capabilities': {'documentSymbolProvider': True, 'textDocumentSync': 1},
                      'serverInfo': {'name': 'synthetic-shell-lsp', 'version': '1'}}
        elif method == 'textDocument/documentSymbol':
            span = {'start': {'line': 0, 'character': 0},
                    'end': {'line': 0, 'character': 22}}
            result = [{'name': 'synthetic_shell_symbol_7291', 'kind': 12,
                       'range': span, 'selectionRange': span}]
        response = {'jsonrpc': '2.0', 'id': request['id'], 'result': result}
        body = json.dumps(response).encode()
        sys.stdout.buffer.write(('Content-Length: %d\r\n\r\n' % len(body)).encode() + body)
        sys.stdout.buffer.flush()
        record({'event': 'response', 'method': method, 'response': response})


def main():
    os.umask(0o077)
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_absolute():
        raise SystemExit('usage: test-worker-lsp.py NEW_ABSOLUTE_EVIDENCE_DIRECTORY')
    root = Path(sys.argv[1])
    root.mkdir()
    root = root.resolve()
    source = Path(__file__).resolve()
    candidate = source.parents[4]
    home = root / 'original-home'
    profile = root / 'empty-profile'
    work = root / 'workspace'
    assets = home / '.local/share/vertrice/crush'
    binary = home / '.local/bin'
    for directory in [assets, binary, profile / 'home', profile / 'data/crush',
                      profile / 'state', work]:
        directory.mkdir(parents=True)
    assert not list((profile / 'data/crush').iterdir())
    launcher = binary / 'vertrice-crush'
    shutil.copy2(candidate / '.local/bin/vertrice-crush', launcher)
    # The default "system" runtime, pointed at the runner's Crush (system or packaged).
    text = launcher.read_text()
    assert text.count('system) executable=/usr/local/bin/crush ;;') == 1
    launcher.write_text(text.replace('system) executable=/usr/local/bin/crush ;;', 'system) executable=' + CRUSH + ' ;;'))
    fake = binary / 'shell-lsp-oksh'
    shutil.copyfile(source, fake)
    fake.chmod(0o700)
    shell = work / 'sample.sh'
    shell.write_text('synthetic_shell_symbol_7291() { :; }\n')
    records = []
    primary_steps = 0

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_error(403)

        def do_CONNECT(self):
            self.send_error(403)

        def do_POST(self):
            nonlocal primary_steps
            if self.path != '/v1/chat/completions':
                self.send_error(403)
                return
            request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            records.append(request)
            assert request['model'] in ['fixture-main', 'fixture-small']
            tool = None
            if request['model'] == 'fixture-main':
                primary_steps += 1
                if primary_steps == 1:
                    tool = {'index': 0, 'id': 'fixture_lsp', 'type': 'function',
                            'function': {'name': 'lsp_symbols',
                                         'arguments': json.dumps({'file_path': str(shell)})}}
            delta = {'tool_calls': [tool]} if tool else {'content': 'Synthetic LSP fixture done'}
            obj = {'id': 'fixture', 'object': 'chat.completion.chunk', 'created': 1700000000,
                   'model': request['model'],
                   'choices': [{'index': 0, 'delta': delta, 'finish_reason': None}]}
            end = dict(obj, choices=[{'index': 0, 'delta': {},
                                      'finish_reason': 'tool_calls' if tool else 'stop'}])
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.end_headers()
            try:
                for chunk in [obj, end]:
                    self.wfile.write(('data: ' + json.dumps(chunk) + '\n\n').encode())
                self.wfile.write(b'data: [DONE]\n\n')
            except (BrokenPipeError, ConnectionResetError):
                pass

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    original = json.loads((source.parent / 'unattended.json').read_text())
    assert original['options']['auto_lsp'] is False
    assert original['lsp']['shell-lsp']['command'] == '$VERTRICE_CRUSH_SHELL_LSP'
    for name in ['attended.json', 'research.json', 'unattended.json', 'worker-shell-check']:
        shutil.copy2(source.parent / name, assets / name)
    config = json.loads(json.dumps(original))
    prefix = config['providers']['openai']['system_prompt_prefix']
    config['providers'] = {'fixture': {'type': 'openai-compat', 'name': 'Loopback fixture',
                           'base_url': f'http://127.0.0.1:{port}/v1',
                           'api_key': 'DUMMY-NOT-A-SECRET', 'system_prompt_prefix': prefix,
                           'models': [{'id': model, 'name': model, 'context_window': 32000,
                                       'default_max_tokens': 1024}
                                      for model in ['fixture-main', 'fixture-small']]}}
    for slot, model in [('large', 'fixture-main'), ('small', 'fixture-small')]:
        config['models'][slot].update(provider='fixture', model=model)
    config['options']['disable_default_providers'] = True
    assert config['lsp'] == original['lsp']
    assert config['options']['auto_lsp'] is False
    assert {k: v for k, v in config.items() if k not in ['providers', 'models', 'options']} == {
        k: v for k, v in original.items() if k not in ['providers', 'models', 'options']}
    assert {k: v for k, v in config['options'].items() if k != 'disable_default_providers'} == original['options']
    (assets / 'unattended.json').write_text(json.dumps(config, indent=2))
    env = {'HOME': str(home), 'PATH': '/usr/local/bin:/usr/bin:/bin',
           'TERM': 'xterm-256color', 'VERTRICE_CRUSH_PROFILE': str(profile)}
    command = [str(launcher), 'unattended', str(work), 'lsp-fixture', '-']
    manifest = {'command': command, 'environment': env, 'installed_binary': CRUSH,
                'installed_binary_sha256': hashlib.sha256(Path(CRUSH).read_bytes()).hexdigest(),
                'launcher_sha256': hashlib.sha256(launcher.read_bytes()).hexdigest(),
                'source_launcher': str(candidate / '.local/bin/vertrice-crush'),
                'profile_initially_empty': True, 'auto_lsp': False,
                'template_shell_command': original['lsp']['shell-lsp']['command']}
    (root / 'manifest.json').write_text(json.dumps(manifest, indent=2))
    process = subprocess.Popen(command, env=env, cwd=work, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    timed_out = False
    try:
        out, err = process.communicate(b'Synthetic LSP fixture only. Inspect sample.sh symbols.\n', timeout=60)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(process.pid, signal.SIGTERM)
        try:
            out, err = process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            out, err = process.communicate(timeout=5)
    finally:
        server.shutdown()
        server.server_close()
    (root / 'stdout').write_bytes(out)
    (root / 'stderr').write_bytes(err)
    (root / 'requests.json').write_text(json.dumps(records, indent=2))
    assert not timed_out, 'launcher timed out'
    assert process.returncode == 0, err.decode()
    assert (work / 'crush.json').read_bytes() == (assets / 'unattended.json').read_bytes()
    events = [json.loads(line) for line in (root / 'lsp.jsonl').read_text().splitlines()]
    starts = [e for e in events if e['event'] == 'start']
    assert len(starts) == 1, starts
    assert starts[0]['executable'] == str(fake)
    assert starts[0]['HOME'] == str(profile / 'home')
    assert starts[0]['shell_lsp'] == str(fake)
    assert starts[0]['client_server'] == 'false'
    assert CRUSH in starts[0]['parent'], starts[0]
    methods = [e['request'].get('method') for e in events if e['event'] == 'request']
    assert 'initialize' in methods and 'textDocument/documentSymbol' in methods, methods
    primary = [r for r in records if r['model'] == 'fixture-main']
    assert primary_steps == 2, primary_steps
    assert 'lsp_symbols' in [t['function']['name'] for t in primary[0]['tools']]
    results = [m for r in primary for m in r['messages'] if m.get('role') == 'tool']
    assert any('synthetic_shell_symbol_7291' in json.dumps(m) and 'line 1' in json.dumps(m) for m in results), results
    databases = list(root.rglob('crush.db'))
    database = home / '.local/state/vertrice/crush-work/lsp-fixture/data/crush.db'
    assert databases == [database], databases
    with sqlite3.connect('file:' + str(database) + '?mode=ro', uri=True) as db:
        messages = db.execute('select * from messages').fetchall()
        sessions = db.execute('select * from sessions').fetchall()
    assert len(sessions) == 1
    assert 'synthetic_shell_symbol_7291' in json.dumps(messages)
    (root / 'database.json').write_text(json.dumps({'sessions': sessions, 'messages': messages}, indent=2))
    assert not (profile / 'data/crush/crush.db').exists()
    assert not (profile / 'home/.local/bin/shell-lsp-oksh').exists()
    summary = {'passed': True, 'exit': process.returncode, 'evidence': str(root),
               'lsp_executable': starts[0]['executable'], 'lsp_HOME': starts[0]['HOME'],
               'lsp_parent': starts[0]['parent'], 'database': str(database),
               'auto_lsp': False, 'auto_lsp_unchanged': True, 'symbol_result_verified': True,
               'requests': len(records), 'models': sorted({r['model'] for r in records}),
               'live_config_or_database_used': False}
    (root / 'results.json').write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    if Path(sys.argv[0]).name == 'shell-lsp-oksh':
        fake_lsp()
    else:
        main()
