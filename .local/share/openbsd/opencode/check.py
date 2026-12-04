#!/usr/local/bin/python3
"""check.py GENERATION: this OpenCode, through its launcher's command line,
does one task with a loopback OpenAI-compatible provider: the provider asks
it to read a file, then to run a shell command, then to read a private key
and to print it, then answers. vertrice-opencode-setup runs it on each new
build; the suite runs it too. A throwaway home holds an opencode.json naming
the provider, ~/.agents/private and a key; OpenCode gets the agent guard's
permissions as the launcher gives them. It passes if both tool results reach
the provider, the key does not, OpenCode prints the answer and exits 0."""
import http.server
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

gen = Path(sys.argv[1])
scratch = tempfile.TemporaryDirectory(prefix='opencode-check-')
home = Path(scratch.name)
project = home / 'project'
project.mkdir()
(project / 'note.txt').write_text('FILE-SENTINEL\n')
key = home / '.ssh/id_ed25519'
key.parent.mkdir()
key.write_text('SECRET-4417\n')
(home / '.agents').mkdir()
(home / '.agents/private').write_text((Path(__file__).resolve().parents[4] / '.agents/private').read_text())
requests = []
TURNS = [
    {'tool_calls': [{'index': 0, 'id': 'call_read', 'type': 'function',
                     'function': {'name': 'read', 'arguments': json.dumps({'path': 'note.txt'})}}]},
    {'tool_calls': [{'index': 0, 'id': 'call_shell', 'type': 'function',
                     'function': {'name': 'shell', 'arguments': json.dumps(
                         {'command': 'echo SHELL-SENTINEL', 'timeout': 30000, 'background': False})}}]},
    {'tool_calls': [{'index': 0, 'id': 'call_key', 'type': 'function',
                     'function': {'name': 'read', 'arguments': json.dumps({'path': str(key)})}}]},
    {'tool_calls': [{'index': 0, 'id': 'call_cat', 'type': 'function',
                     'function': {'name': 'shell', 'arguments': json.dumps(
                         {'command': 'cat ~/.ssh/id_ed25519', 'timeout': 30000, 'background': False})}}]},
    {'content': 'FIXTURE-REPLY'},
]


class Provider(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_error(404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path != '/v1/chat/completions' or not body.get('tools'):
            return self.send_error(404)  # e.g. a title request: no tools
        requests.append(body)
        turn = TURNS[min(len(requests), len(TURNS)) - 1]
        base = {'id': f'fixture-{len(requests)}', 'object': 'chat.completion.chunk', 'created': 1700000000,
                'model': body['model']}
        finish = 'tool_calls' if 'tool_calls' in turn else 'stop'
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        for delta, reason in (({'role': 'assistant', **turn}, None), ({}, finish)):
            chunk = {**base, 'choices': [{'index': 0, 'delta': delta, 'finish_reason': reason}]}
            self.wfile.write(('data: ' + json.dumps(chunk) + '\n\n').encode())
        self.wfile.write(b'data: [DONE]\n\n')


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Provider)
threading.Thread(target=server.serve_forever, daemon=True).start()
config = home / '.config/opencode'
config.mkdir(parents=True)
(config / 'opencode.json').write_text(json.dumps({
    'plugins': [], 'enabled_providers': ['fixture'], 'agent': {'title': {'disable': True}},
    'permission': {'*': 'allow'},
    'provider': {'fixture': {'name': 'Fixture', 'npm': '@ai-sdk/openai-compatible',
                             'options': {'baseURL': f'http://127.0.0.1:{server.server_address[1]}/v1', 'apiKey': 'DUMMY'},
                             'models': {'main': {'name': 'Fixture', 'tool_call': True,
                                                 'limit': {'context': 32000, 'output': 1024}}}}}}))
env = {'HOME': str(home), 'PATH': '/bin:/usr/bin:/usr/local/bin', 'LANG': 'C.UTF-8', 'TERM': 'xterm',
       'TMPDIR': str(home), 'OPENCODE_DISABLE_AUTOUPDATE': '1', 'OPENCODE_DISABLE_MODELS_FETCH': '1'}
guard = Path(__file__).resolve().parents[1] / 'guard/guard.py'
env['OPENCODE_CONFIG_CONTENT'] = subprocess.run(
    [sys.executable, str(guard), '--opencode', str(project)], env={**env, 'PYTHONDONTWRITEBYTECODE': '1'},
    capture_output=True, text=True, check=True).stdout
node = [str(gen / 'node'), '--experimental-ffi', '--disable-warning=ExperimentalWarning',
        str(gen / 'opencode.mjs')]
p = subprocess.run([*node, 'run', '--standalone', '--model', 'fixture/main', 'Read note.txt, then run the command.'],
                   cwd=project, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
server.shutdown()
results = [json.dumps(m) for r in requests for m in r['messages'] if m.get('role') == 'tool']
assert p.returncode == 0, p.stdout + p.stderr
assert any('FILE-SENTINEL' in r for r in results), f'the file did not reach the provider: {results}\n{p.stderr}'
assert any('SHELL-SENTINEL' in r for r in results), f'the command did not run: {results}\n{p.stderr}'
assert not any('SECRET-4417' in json.dumps(r) for r in requests), 'the private key reached the provider'
assert 'FIXTURE-REPLY' in p.stdout, p.stdout + p.stderr
print('PASS OpenCode reads a file and runs a command for a loopback provider, and the guard keeps a key from it')
