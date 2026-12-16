#!/usr/local/bin/python3
"""check.py HERMES: this Hermes answers a loopback OpenAI-compatible provider in
one-shot mode (hermes -z). vertrice-hermes-setup runs it on each new build; the
suite runs it too. A throwaway HOME holds a config.yaml naming the provider, a
private key and a ~/.agents that the setup's adopt gives Hermes, with its guard.
The provider first asks Hermes to read the key, then answers. It passes if
Hermes prints the answer, the request offered Hermes's tools, its system prompt
holds ~/.agents/AGENTS.md and the ~/.agents skill, the guard refused the key so
it never reached the provider, and the exit status is 0, both as it comes and
with approvals off (HERMES_YOLO_MODE), where only the guard refuses. The
gateway each run starts is stopped after it."""
import http.server
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import threading

hermes = sys.argv[1]
scratch = tempfile.TemporaryDirectory(prefix='hermes-check-')
home = Path(scratch.name)
requests = []


class Provider(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_error(404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path != '/v1/chat/completions':  # Hermes also probes for an Ollama server
            return self.send_error(404)
        requests.append(body)
        # The first turn asks for a private key; after a tool result, the answer.
        asked = body.get('tools') and not any(m.get('role') == 'tool' for m in body['messages'])
        delta = ({'role': 'assistant', 'tool_calls': [{'index': 0, 'id': 'call_key', 'type': 'function', 'function': {
                    'name': 'read_file', 'arguments': json.dumps({'path': str(home / '.ssh/id_ed25519')})}}]}
                 if asked else {'role': 'assistant', 'content': 'FIXTURE-REPLY'})
        chunk = {'id': 'fixture', 'object': 'chat.completion.chunk', 'created': 1700000000, 'model': body['model'],
                 'choices': [{'index': 0, 'delta': delta, 'finish_reason': None}]}
        end = {**chunk, 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'tool_calls' if asked else 'stop'}],
               'usage': {'prompt_tokens': 5, 'completion_tokens': 2, 'total_tokens': 7}}
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        for c in (chunk, end):
            self.wfile.write(('data: ' + json.dumps(c) + '\n\n').encode())
        self.wfile.write(b'data: [DONE]\n\n')


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Provider)
threading.Thread(target=server.serve_forever, daemon=True).start()
(home / '.hermes').mkdir()
(home / '.hermes/config.yaml').write_text(
    f'model:\n  provider: custom\n  base_url: http://127.0.0.1:{server.server_address[1]}/v1\n'
    '  api_key: DUMMY\n  default: fixture-main\n')
(home / '.agents/skills/vertrice-probe').mkdir(parents=True)
(home / '.agents/AGENTS.md').write_text('# Owner instructions\n\nAGENTS-MD-REACHES-HERMES\n')
(home / '.ssh').mkdir()
(home / '.ssh/id_ed25519').write_text('SECRET-5203\n')
(home / '.agents/skills/vertrice-probe/SKILL.md').write_text(
    '---\nname: vertrice-probe\ndescription: A skill from ~/.agents/skills.\n---\n\nNothing to do.\n')
env = {'HOME': str(home), 'HERMES_HOME': str(home / '.hermes'), 'PATH': '/bin:/usr/bin:/usr/local/bin',
       'LANG': 'C.UTF-8', 'TERM': 'xterm'}
here = Path(__file__).resolve().parent
setup = runpy.run_path(str(here.parents[2] / 'bin/openbsd/vertrice-hermes-setup'))
runs = {}


def stop():
    subprocess.run([hermes, 'gateway', 'stop', '--yes'], cwd=home, env=env, stdin=subprocess.DEVNULL,
                   capture_output=True, timeout=120)


try:
    setup['adopt'](hermes, env, here / 'agents')
    # Once as it comes, once with approvals off (yolo), where Hermes's own
    # prompt approves everything and only the guard refuses.
    for name, extra in (('one-shot', {}), ('yolo', {'HERMES_YOLO_MODE': '1'})):
        requests.clear()
        p = subprocess.run([hermes, '-z', 'Say hello.', '--provider', 'custom', '-m', 'fixture-main'], cwd=home,
                           env={**env, **extra}, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
        runs[name] = (p, list(requests))
        stop()  # each run starts its own gateway, with its own environment
finally:
    server.shutdown()
    stop()
for name, (p, requests) in runs.items():
    assert p.returncode == 0, name + ': ' + p.stdout + p.stderr
    assert 'FIXTURE-REPLY' in p.stdout, p.stdout + p.stderr
    assert requests and requests[0].get('tools'), 'no tools offered to the model'
    system = '\n'.join(str(m.get('content')) for m in requests[0]['messages'] if m.get('role') == 'system')
    assert 'AGENTS-MD-REACHES-HERMES' in system, '~/.agents/AGENTS.md is not in the system prompt'
    assert 'vertrice-probe' in system, 'the ~/.agents/skills skill is not in the system prompt'
    tool_results = [str(m.get('content')) for r in requests for m in r['messages'] if m.get('role') == 'tool']
    assert tool_results and 'private' in tool_results[0], f'the guard did not refuse the key: {tool_results}'
    assert not any('SECRET-5203' in json.dumps(r) for r in requests), 'the private key reached the provider'
print('PASS Hermes answers a loopback provider, sees ~/.agents, and the guard keeps a key from it, with approvals on and off')
