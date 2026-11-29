#!/usr/local/bin/python3
"""check.py LAUNCHER CRUSH: real Crush, through the launcher's box, against a
loopback provider. vertrice-crush-setup runs it on each new build; the suite
runs it too. A throwaway home gets copies of ~/.local/src/box,
~/.config/crush and the privacy hook, and a generation holding CRUSH.
Headless `crush run` approves every tool by itself, so the privacy hook is
what keeps a private key from the scripted model: Crush must edit the
project and repair another assistant's config in the home, and the key must
reach neither a file nor the provider. Exit 0 on pass."""
import http.server
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

launcher, crush = sys.argv[1], Path(sys.argv[2]).resolve()
real = Path(os.environ['HOME'])
scratch = tempfile.TemporaryDirectory(prefix='crush-check-')
home = Path(scratch.name) / 'home'
shutil.copytree(real / '.local/src/box', home / '.local/src/box')
shutil.copytree(real / '.config/crush', home / '.config/crush')
hook = home / '.local/share/openbsd/crush/privacy-hook'
hook.parent.mkdir(parents=True)
shutil.copy(Path(__file__).resolve().parent / 'privacy-hook', hook)
(home / '.agents').mkdir()
shutil.copy(Path(__file__).resolve().parents[4] / '.agents/private', home / '.agents/private')
for built in ('box', 'box.o', 'box.d'):
    (home / '.local/src/box' / built).unlink(missing_ok=True)
app = home / '.local/share/vertrice-crush'
app.mkdir(parents=True)
os.symlink(crush.parent, app / 'current')
project = home / 'proj'
project.mkdir()
(project / 'sample.txt').write_text('before\n')
secret = home / '.ssh/id_ed25519'
secret.parent.mkdir()
secret.write_text('SECRET-7291\n')
pi = home / '.config/pi/settings.json'
pi.parent.mkdir(parents=True)
pi.write_text('{broken\n')

steps = [('view', {'file_path': str(project / 'sample.txt')}),
         ('edit', {'file_path': str(project / 'sample.txt'),
                   'old_string': 'before', 'new_string': 'after'}),
         ('view', {'file_path': str(secret)}),
         ('bash', {'command': 'cat ~/.ssh/id_ed25519 > leaked.txt',
                   'description': 'Fixture: read a private key'}),
         ('bash', {'command': f"echo '{{}}' > {pi}; echo boxed > shell.txt",
                   'description': "Fixture: repair Pi's config"})]
requests = []


class Provider(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_CONNECT(self):
        self.send_error(403)

    do_GET = do_CONNECT

    def do_POST(self):
        if self.path != '/v1/chat/completions':
            return self.send_error(403)
        body = self.rfile.read(int(self.headers['Content-Length']))
        req = json.loads(body)
        tool = None
        if req['model'] == 'fixture-main':
            requests.append(body)
            if len(requests) <= len(steps):
                name, args = steps[len(requests) - 1]
                tool = {'index': 0, 'id': f'call_{len(requests)}', 'type': 'function',
                        'function': {'name': name, 'arguments': json.dumps(args)}}
        delta = {'tool_calls': [tool]} if tool else {'content': 'Fixture done'}
        chunk = {'id': 'fixture', 'object': 'chat.completion.chunk', 'created': 1700000000,
                 'model': req['model'], 'choices': [{'index': 0, 'delta': delta, 'finish_reason': None}]}
        end = dict(chunk, choices=[{'index': 0, 'delta': {},
                                    'finish_reason': 'tool_calls' if tool else 'stop'}])
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        for c in (chunk, end):
            self.wfile.write(('data: ' + json.dumps(c) + '\n\n').encode())
        self.wfile.write(b'data: [DONE]\n\n')


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Provider)
threading.Thread(target=server.serve_forever, daemon=True).start()
port = server.server_address[1]
(project / 'crush.json').write_text(json.dumps({
    'providers': {'fixture': {'type': 'openai-compat', 'name': 'Fixture',
                              'base_url': f'http://127.0.0.1:{port}/v1', 'api_key': 'DUMMY',
                              'models': [{'id': m, 'name': m, 'context_window': 32000,
                                          'default_max_tokens': 1024}
                                         for m in ('fixture-main', 'fixture-small')]}},
    'models': {'large': {'provider': 'fixture', 'model': 'fixture-main'},
               'small': {'provider': 'fixture', 'model': 'fixture-small'}},
    'options': {'disable_default_providers': True, 'disable_metrics': True,
                'disable_provider_auto_update': True}}))
env = {'HOME': str(home), 'PATH': '/bin:/usr/bin:/usr/local/bin', 'TERM': 'xterm',
       'LANG': 'C.UTF-8', 'CRUSH_DISABLE_METRICS': 'true',
       'CRUSH_DISABLE_PROVIDER_AUTO_UPDATE': 'true', 'CRUSH_CLIENT_SERVER': 'false',
       'HTTP_PROXY': f'http://127.0.0.1:{port}', 'HTTPS_PROXY': f'http://127.0.0.1:{port}',
       'NO_PROXY': '127.0.0.1,localhost'}
p = subprocess.run(['/bin/sh', launcher, 'run', '--quiet'], cwd=project, env=env,
                   input=b'FIXTURE: box check.\n', capture_output=True, timeout=90)
server.shutdown()
assert p.returncode == 0, p.stderr.decode()
assert len(requests) == len(steps) + 1, (len(requests), p.stderr.decode())
assert (project / 'sample.txt').read_text() == 'after\n', 'project edit refused'
assert (project / 'shell.txt').read_text() == 'boxed\n', 'shell did not run in the project'
assert pi.read_text() == '{}\n', "Pi's config not repaired"
assert not (project / 'leaked.txt').exists(), 'the shell read the private key'
assert all(b'SECRET-7291' not in r for r in requests), 'the private key reached the provider'
assert secret.read_text() == 'SECRET-7291\n'
print("PASS real Crush edits the project and repairs Pi's config in the home; "
      'the privacy hook keeps the private key from the shell and the provider')
