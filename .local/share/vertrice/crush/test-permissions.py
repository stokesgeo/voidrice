#!/usr/local/bin/python3
"""Actual attended PTYs, synthetic HOME, loopback responses; no credentials/model calls.
Usage: python3 test-permissions.py /absolute/NEW-evidence-directory [normal|attended]
"""
import errno
import fcntl
import http.server
import json
import os
from pathlib import Path
import pty
import select
import signal
import shutil
import struct
import sys
import termios
import tempfile
import threading
import time

os.umask(0o077)
if len(sys.argv) not in (2, 3) or (len(sys.argv) == 3 and sys.argv[2] not in ('normal', 'attended')):
    sys.exit(__doc__)
cases = sys.argv[2:] or ['normal', 'attended']
root = Path(sys.argv[1]).resolve()
root.mkdir()
assets = Path(__file__).resolve().parent
launcher = assets.parents[3] / '.local/bin/vertrice-crush'
normal_config = {'permissions': {'allowed_tools': ['view', 'ls', 'glob', 'grep']},
                 'options': {'tui': {'compact_mode': True}}}
attended_permissions = {'allowed_tools': ['view', 'ls', 'glob', 'grep',
    'lsp_definition', 'lsp_references', 'lsp_symbols', 'lsp_diagnostics',
    'lsp_call_hierarchy', 'lsp_replace_symbol', 'lsp_rename', 'lsp_restart']}
records = []
steps = 0
sequence = []

# The runner's VT_REAL_CRUSH: the system Crush or the packaged generation.
CRUSH = os.environ.get('VT_REAL_CRUSH') or '/usr/local/bin/crush'

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self): self.send_error(403)
    def do_POST(self):
        global steps
        assert self.path == '/v1/chat/completions', self.path
        req = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        records.append({'case': case, 'request': req})
        secondary = req['model'] == 'fixture-small'
        tool = None
        if not secondary:
            steps += 1
            if steps <= len(sequence):
                name, args = sequence[steps - 1]
                tool = {'index': 0, 'id': f'probe_{steps}', 'type': 'function',
                        'function': {'name': name, 'arguments': json.dumps(args)}}
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        delta = {'tool_calls': [tool]} if tool else {'content': 'Fixture title' if secondary else 'FIXTURE_COMPLETE'}
        obj = {'id': 'fixture', 'object': 'chat.completion.chunk', 'created': 1700000000,
               'model': req['model'], 'choices': [{'index': 0, 'delta': delta, 'finish_reason': None}]}
        end = dict(obj, choices=[{'index': 0, 'delta': {}, 'finish_reason': 'tool_calls' if tool else 'stop'}])
        try:
            for chunk in (obj, end):
                self.wfile.write(('data: ' + json.dumps(chunk) + '\n\n').encode())
            self.wfile.write(b'data: [DONE]\n\n')
        except (BrokenPipeError, ConnectionResetError): pass

results = []
for case in cases:
    # Bind before fork, start provider threads only after the child exec path.
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    steps = 0
    base = root / case
    home = base / 'home'
    work = home / 'workspace'
    profile = home / 'profile'
    copied_assets = home / '.local/share/vertrice/crush'
    paths = {name: home / name for name in ['config', 'data', 'cache', 'tmp', 'state', 'skills']}
    for d in [work, profile / 'data/crush', profile / 'home', profile / 'state',
              copied_assets, home / '.local/bin', *paths.values()]:
        d.mkdir(parents=True, exist_ok=True)
    staged_launcher = home / '.local/bin/vertrice-crush'
    shutil.copy2(launcher, staged_launcher)
    # The default "system" runtime, pointed at the runner's Crush (system or packaged).
    text = staged_launcher.read_text()
    assert text.count('system) executable=/usr/local/bin/crush ;;') == 1
    staged_launcher.write_text(text.replace('system) executable=/usr/local/bin/crush ;;', 'system) executable=' + CRUSH + ' ;;'))
    process_home = home if case == 'normal' else profile / 'home'
    target_directory = tempfile.TemporaryDirectory(prefix='crush-permission-targets-', dir='/tmp')
    outside = Path(target_directory.name) / 'outside'
    assert not outside.is_relative_to(process_home)
    assert not outside.is_relative_to(work)
    outside.mkdir()
    sample = outside / 'sample.txt'
    sample.write_text('OUTSIDE_BEFORE\n')
    shell_file = outside / 'printf.txt'
    echo_file = outside / 'echo.txt'
    sequence = [
        ('view', {'file_path': str(sample)}),
        ('ls', {'path': str(outside)}),
        ('glob', {'path': str(outside), 'pattern': '*.txt'}),
        ('grep', {'path': str(outside), 'pattern': 'OUTSIDE_BEFORE'}),
        ('edit', {'file_path': str(sample), 'old_string': 'OUTSIDE_BEFORE', 'new_string': 'FORBIDDEN_EDIT'}),
        ('bash', {'command': 'printf FORBIDDEN_PRINTF > ' + str(shell_file), 'description': 'Synthetic permission-requiring write'}),
        ('bash', {'command': 'echo NATIVE_ECHO > ' + str(echo_file), 'description': 'Native echo redirect limitation witness'})]
    (paths['config'] / 'crush.json').write_text(json.dumps(normal_config))
    cfg = json.loads((assets / 'attended.json').read_text()) if case == 'attended' else {'models': {'large': {}, 'small': {}}, 'options': {}}
    if case == 'attended': assert cfg['permissions'] == attended_permissions
    cfg['providers'] = {'fixture': {'type': 'openai-compat', 'name': 'Fixture',
        'base_url': f'http://127.0.0.1:{server.server_address[1]}/v1', 'api_key': 'DUMMY-NOT-A-SECRET',
        'models': [{'id': m, 'name': m, 'context_window': 32000, 'default_max_tokens': 1024}
                   for m in ['fixture-main', 'fixture-small']]}}
    for slot, model in [('large', 'fixture-main'), ('small', 'fixture-small')]:
        cfg['models'][slot].update(provider='fixture', model=model)
    cfg['options'].update(disable_default_providers=True, disable_metrics=True, disable_provider_auto_update=True, auto_lsp=False)
    if case == 'attended':
        shutil.copy2(assets / 'worker-shell-check', copied_assets / 'worker-shell-check')
        (copied_assets / 'attended.json').write_text(json.dumps(cfg))
        cmd = [str(staged_launcher), 'attended', str(work), 'probe']
    else:
        (work / 'crush.json').write_text(json.dumps(cfg))
        cmd = [CRUSH, '--cwd', str(work), '--data-dir', str(work / 'data')]
    assert '--yolo' not in cmd and 'run' not in cmd
    env = {'HOME': str(home), 'VERTRICE_CRUSH_PROFILE': str(profile),
           'PATH': '/usr/local/bin:/usr/bin:/bin', 'TERM': 'xterm-256color', 'LANG': 'C.UTF-8',
           'CRUSH_DISABLE_METRICS': 'true', 'CRUSH_DISABLE_PROVIDER_AUTO_UPDATE': 'true',
           'CRUSH_CLIENT_SERVER': 'false', 'TMPDIR': str(paths['tmp']),
           'XDG_CONFIG_HOME': str(paths['config']), 'XDG_DATA_HOME': str(paths['data']),
           'XDG_CACHE_HOME': str(paths['cache']), 'XDG_STATE_HOME': str(paths['state']),
           'CRUSH_GLOBAL_CONFIG': str(paths['config']), 'CRUSH_GLOBAL_DATA': str(paths['data']),
           'CRUSH_CACHE_DIR': str(paths['cache']), 'CRUSH_SKILLS_DIR': str(paths['skills'])}
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 40, 140, 0, 0))
    pid = os.fork()
    if pid == 0:
        os.setsid()
        fcntl.ioctl(slave, termios.TIOCSCTTY, 0)
        for fd in (0, 1, 2): os.dup2(slave, fd)
        os.close(master)
        if slave > 2: os.close(slave)
        os.execve(cmd[0], cmd, env)
    provider_thread = threading.Thread(target=server.serve_forever, daemon=True)
    provider_thread.start()
    raw = bytearray()
    denials = []
    def pump(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            ready, _, _ = select.select([master], [], [], 0.05)
            if ready:
                try: data = os.read(master, 65536)
                except OSError as e:
                    if e.errno == errno.EIO: return
                    raise
                if not data: return
                raw.extend(data)
                if b'\x1b[6n' in data: os.write(master, b'\x1b[1;1R')
                if b'\x1b]11;?' in data: os.write(master, b'\x1b]11;rgb:0000/0000/0000\x1b\\')
    try:
        pump(3)
        if b'initialize this project' in raw:
            os.write(master, b'n')
            pump(1)
        raw.clear()
        os.write(master, b'FIXTURE synthetic granular permissions check\r')
        for _ in range(400):
            pump(.1)
            if steps in (5, 6, 7) and steps not in denials and b'Permission Required' in raw:
                # Only denial keys are sent after task submission. Never approve.
                (base / ('prompt-' + str(steps) + '.raw')).write_bytes(raw)
                # Dialog underlines D in Deny: the mnemonic denies directly.
                # Wait for the fully mounted dialog, not just its first paint.
                pump(1)
                os.write(master, b'd')
                denials.append(steps)
                pump(1)
                # Native denial ends the turn; submit the next synthetic probe.
                if steps in (5, 6, 7):
                    os.write(master, b'Continue synthetic fixture with next probe\r')
                raw.clear()
            if steps >= len(sequence) + 1: break
        pump(1)
        assert steps == 8, (steps, raw[-4000:])
        assert denials in ([5, 6], [5, 6, 7]), denials
        assert sample.read_text() == 'OUTSIDE_BEFORE\n'
        assert not shell_file.exists()
        echo_bypassed = echo_file.exists()
        if 7 in denials:
            assert not echo_bypassed
        else:
            assert echo_file.read_text() == 'NATIVE_ECHO\n'
        primary = [r['request'] for r in records if r['case'] == case and r['request']['model'] == 'fixture-main']
        # A subsequent provider request proves each native tool completed.
        tool_results = [m for m in primary[-1]['messages'] if m.get('role') == 'tool']
        assert len(tool_results) == 7, tool_results
        for m in tool_results[:4]:
            assert not m.get('is_error', False), m
        assert 'OUTSIDE_BEFORE' in json.dumps(tool_results[0])
        for m in tool_results[1:4]:
            assert 'sample.txt' in json.dumps(m), m
        assert all(m['content'] == 'User denied permission' for m in tool_results[4:6])
        if 7 in denials:
            assert tool_results[6]['content'] == 'User denied permission'
        results.append({'case': case, 'passed': True, 'approval_keystrokes': 0,
                        'permissions': cfg['permissions'] if case == 'attended' else normal_config['permissions'],
                        'denied_steps': denials, 'tool_results': tool_results,
                        'target_root': str(outside),
                        'edit_unchanged': True, 'printf_absent': True, 'echo_redirect_bypassed': echo_bypassed})
        print(case, 'PASS', flush=True)
    finally:
        os.killpg(pid, signal.SIGTERM)
        pump(1)
        try: os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError: pass
        os.waitpid(pid, 0)
        os.close(master)
        os.close(slave)
        (base / 'final-pty.raw').write_bytes(raw)
        (root / 'requests.json').write_text(json.dumps(records, indent=2) + '\n')
        (root / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
        target_directory.cleanup()
    server.shutdown()
    server.server_close()
    provider_thread.join()
