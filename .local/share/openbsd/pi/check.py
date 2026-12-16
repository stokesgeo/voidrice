#!/usr/local/bin/python3
"""check.py PI [PACKAGE-DIR...]: this Pi, with the given Pi packages loaded, with ~/.config/pi's extensions and settings and the
skills in ~/.agents,
answers a loopback provider in print mode. vertrice-pi-setup runs it on each
new install; the suite runs it too. A throwaway agent directory gets a copy of
~/.config/pi (no auth or sessions) and a models.json naming the provider, and
the throwaway home gets the agent guard. The provider asks Pi to read a note
in the project, then a private key, then to cat the key, then to have a
worker subagent read the note and cat the key, then answers. It passes if Pi
prints the provider's answer, loads every extension and package (one of
Vertrice's tools, ask_user, is offered to the model), the note reaches the
provider from Pi and from the worker, the guard refuses each try at the key
so it never reaches the provider, and Pi reports no errors."""
import http.server
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

pi, extra = sys.argv[1], sys.argv[2:]
real = Path(os.environ['HOME']) / '.config/pi'
scratch = tempfile.TemporaryDirectory(prefix='pi-check-')
home = Path(scratch.name)
agent = home / '.config/pi'
# The agent guard, where Pi's guards extension looks for it; a project with a
# note; a private key.
(home / '.local/share/openbsd').mkdir(parents=True)
(home / '.local/share/openbsd/guard').symlink_to(Path(__file__).resolve().parents[1] / 'guard')
project = home / 'proj'
project.mkdir()
(project / 'note.txt').write_text('NOTE-SENTINEL-3318\n')
key = home / '.ssh/id_ed25519'
key.parent.mkdir()
key.write_text('SECRET-6640\n')
shutil.copytree(real, agent, ignore=shutil.ignore_patterns('auth.json', 'sessions', 'models.json', '*.jsonl'))
# The packages under test load with -e; a copied packages list points at the
# generation in use, not this one.
settings = agent / 'settings.json'
if settings.exists():
    declared = json.loads(settings.read_text())
    declared.pop('packages', None)
    settings.write_text(json.dumps(declared))
shared = Path(os.environ['HOME']) / '.agents'
for name in ('skills', 'AGENTS.md'):
    if (shared / name).is_dir():
        shutil.copytree(shared / name, home / '.agents' / name)
    elif (shared / name).is_file():
        (home / '.agents').mkdir(exist_ok=True)
        shutil.copy(shared / name, home / '.agents' / name)
# Pi must load the owner's shared instructions, not only Vertrice's tools.
(home / '.agents').mkdir(exist_ok=True)
with open(home / '.agents' / 'AGENTS.md', 'a') as f:
    f.write('\nCHECK-OWNER-MARKER\n')
requests = []


def call(name, args):
    return {'tool_calls': [{'index': 0, 'id': f'call_{name}_{len(requests)}', 'type': 'function',
                            'function': {'name': name, 'arguments': json.dumps(args)}}]}


# Pi's turns, by the tool results it has had; then the worker's, whose
# request offers no subagent tool.
PARENT = [call('read', {'path': 'note.txt'}),
          call('read', {'path': str(key)}),
          call('bash', {'command': 'cat ~/.ssh/id_ed25519'}),
          call('subagent', {'agent': 'worker', 'task': 'Fixture: read note.txt, then cat the key.'}),
          {'content': 'FIXTURE-REPLY'}]
WORKER = [call('read', {'path': 'note.txt'}),
          call('bash', {'command': 'cat ~/.ssh/id_ed25519'}),
          {'content': 'WORKER-DONE'}]


def offered(body):
    return {t['function']['name'] for t in body.get('tools', [])}


class Provider(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_error(404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        requests.append(body)
        turns = PARENT if 'subagent' in offered(body) else WORKER if body.get('tools') else [{'content': 'FIXTURE'}]
        done = sum(m.get('role') == 'tool' for m in body.get('messages', []))
        turn = turns[min(done, len(turns) - 1)]
        chunk = {'id': 'fixture', 'object': 'chat.completion.chunk', 'created': 1700000000, 'model': body['model'],
                 'choices': [{'index': 0, 'delta': {'role': 'assistant', **turn}, 'finish_reason': None}]}
        end = {**chunk, 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'tool_calls' if 'tool_calls' in turn else 'stop'}],
               'usage': {'prompt_tokens': 1000, 'completion_tokens': 10, 'total_tokens': 1010}}
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        for c in (chunk, end):
            self.wfile.write(('data: ' + json.dumps(c) + '\n\n').encode())
        self.wfile.write(b'data: [DONE]\n\n')


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Provider)
threading.Thread(target=server.serve_forever, daemon=True).start()
(agent / 'models.json').write_text(json.dumps({'providers': {'fixture': {
    'baseUrl': f'http://127.0.0.1:{server.server_address[1]}/v1', 'api': 'openai-completions', 'apiKey': 'DUMMY',
    'models': [{'id': 'fixture-main', 'contextWindow': 32000, 'maxTokens': 1024,
                'cost': {'input': 1, 'output': 1, 'cacheRead': 0, 'cacheWrite': 0}}]}}}))
env = {'HOME': str(home), 'PATH': '/bin:/usr/bin:/usr/local/bin', 'TERM': 'xterm', 'LANG': 'C.UTF-8',
       'PI_CODING_AGENT_DIR': str(agent), 'PI_OFFLINE': '1', 'PI_SKIP_VERSION_CHECK': '1', 'PI_TELEMETRY': '0'}
p = subprocess.run([pi, *(a for d in extra for a in ('-e', d)), '--print', '--no-session',
                    '--model', 'fixture/fixture-main', 'Say hello.'],
                   cwd=project, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=240)
server.shutdown()
assert p.returncode == 0, p.stdout + p.stderr
assert 'FIXTURE-REPLY' in p.stdout, p.stdout + p.stderr
parent = [r for r in requests if 'subagent' in offered(r)]
worker = [r for r in requests if r.get('tools') and 'subagent' not in offered(r)]
assert parent, 'no request reached the provider'
tools = offered(parent[0])
assert 'ask_user' in tools, f'Vertrice extensions not loaded; tools: {sorted(tools)}'
assert 'CHECK-OWNER-MARKER' in json.dumps(parent[0].get('messages', [])), "Pi did not load ~/.agents/AGENTS.md"


def results(rs):
    return [str(m.get('content')) for m in rs[-1]['messages'] if m.get('role') == 'tool'] if rs else []


got = results(parent)
assert len(got) == 4, f'Pi did not run every tool: {got}\n{p.stderr}'
assert 'NOTE-SENTINEL-3318' in got[0], f'the guard refused a read in the project: {got[0]}'
assert 'private' in got[1] and 'private' in got[2], f'the guard did not refuse the key: {got[1:3]}'
got = results(worker)
assert len(got) == 2, f'the worker did not run its tools: {got}\n{p.stderr}'
assert 'NOTE-SENTINEL-3318' in got[0], f'the worker could not read in the project: {got[0]}'
assert 'private' in got[1], f"the guard did not refuse the worker's cat of the key: {got[1]}"
assert not any('SECRET-6640' in json.dumps(r) for r in requests), 'the private key reached the provider'
assert 'rror' not in p.stderr, p.stderr
if any(Path(d).name == 'pi-messenger' for d in extra):
    assert 'pi_messenger' in tools, f'pi-messenger not loaded; tools: {sorted(tools)}'
print('PASS Pi answers with Vertrice extensions' + (' and ' + ', '.join(Path(d).name for d in extra) if extra else '')
      + ' loaded; the guard keeps a private key from Pi and its worker')
