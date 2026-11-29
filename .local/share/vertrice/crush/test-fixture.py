#!/usr/local/bin/python3
"""Credential-free actual Crush requests. Usage: test-fixture.py NEW_EVIDENCE_DIR.
Runs only in the supplied disposable directory. No production profile is used.
"""
import http.server
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import threading
import time

os.umask(0o077)
root = Path(sys.argv[1]).resolve()
root.mkdir()  # Never overwrite old evidence.
assets = Path(__file__).resolve().parent
records = []
case = ''
steps = 0


# The runner's VT_REAL_CRUSH: the system Crush or the packaged generation.
CRUSH = os.environ.get('VT_REAL_CRUSH') or '/usr/local/bin/crush'

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_CONNECT(self):
        self.send_error(403)

    def do_GET(self):
        self.send_error(403)

    def do_POST(self):
        global steps
        if self.path != '/v1/chat/completions':
            self.send_error(403)
            return
        req = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        # Fixture bodies only; never record headers (including dummy auth).
        records.append({'case': case, 'request': req})
        secondary = req['model'] == 'fixture-small'
        tool = None
        if not secondary:
            steps += 1
            sequence = {
                'unattended': [('view', {'file_path': str(work / 'sample.txt')}),
                               ('edit', {'file_path': str(work / 'sample.txt'),
                                         'old_string': 'before', 'new_string': 'after'}),
                               ('bash', {'command': 'printf fixture > shell.txt',
                                         'description': 'Fixture shell write'}),
                               ('question', {'question': 'DISABLED negative probe'})],
                'attended': [('bash', {'command': 'printf fixture > shell.txt',
                                       'description': 'Fixture shell write'})],
                'research': [('edit', {'file_path': str(work / 'sample.txt'),
                                       'old_string': 'before', 'new_string': 'bad'}),
                             ('question', {'question': 'DISABLED negative probe'})],
            }[case]
            if steps <= len(sequence):
                name, args = sequence[steps - 1]
                tool = {'index': 0, 'id': f'fixture_{steps}', 'type': 'function',
                        'function': {'name': name, 'arguments': json.dumps(args)}}
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.end_headers()
        delta = {'tool_calls': [tool]} if tool else {'content': 'Fixture title' if secondary else 'Fixture done'}
        obj = {'id': 'fixture', 'object': 'chat.completion.chunk', 'created': 1700000000,
               'model': req['model'], 'choices': [{'index': 0, 'delta': delta, 'finish_reason': None}]}
        end = dict(obj, choices=[{'index': 0, 'delta': {}, 'finish_reason': 'tool_calls' if tool else 'stop'}])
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
results = []
for case in ['unattended', 'attended', 'research']:
    steps = 0
    base = root / case
    work = base / 'workspace'
    for d in ['workspace', 'home', 'config', 'data', 'cache', 'state', 'skills', 'tmp']:
        (base / d).mkdir(parents=True)
    (work / 'sample.txt').write_text('before\n')
    guide = assets.parents[3] / '.config/crush/CRUSH.md'
    (base / 'config/CRUSH.md').write_bytes(guide.read_bytes())
    skill = assets.parents[3] / '.config/crush/skills/coding-workflow/SKILL.md'
    skill_target = base / 'skills/coding-workflow/SKILL.md'
    skill_target.parent.mkdir()
    skill_target.write_bytes(skill.read_bytes())
    project_context = work / 'AGENTS.md'
    project_context.write_text('PROJECT_CONTEXT_CHECK_7291: Preserve the synthetic sample.\n')
    cfg = json.loads((assets / (case + '.json')).read_text())
    # Validate shipped identities/caps/reasoning BEFORE any fixture mutation.
    original_models = json.loads(json.dumps(cfg['models']))
    for slot in ['large', 'small']:
        assert original_models[slot]['provider'] == 'openai', (case, slot)
        assert original_models[slot]['model'] == 'gpt-5.6-luna', (case, slot)
        assert original_models[slot]['max_tokens'] == 1024, (case, slot)
        assert original_models[slot]['reasoning_effort'] == 'low', (case, slot)
    prefix = cfg['providers']['openai']['system_prompt_prefix']
    cfg['providers'] = {'fixture': {'type': 'openai-compat', 'name': 'Fixture only',
                                    'base_url': f'http://127.0.0.1:{port}/v1',
                                    'api_key': 'DUMMY-NOT-A-SECRET', 'system_prompt_prefix': prefix,
                                    'models': [{'id': m, 'name': m, 'context_window': 32000,
                                                'default_max_tokens': 1024}
                                               for m in ['fixture-main', 'fixture-small']]}}
    for slot, model in [('large', 'fixture-main'), ('small', 'fixture-small')]:
        cfg['models'][slot]['provider'] = 'fixture'
        cfg['models'][slot]['model'] = model
        assert {k: v for k, v in cfg['models'][slot].items() if k not in ('provider', 'model')} == {
            k: v for k, v in original_models[slot].items() if k not in ('provider', 'model')}
    (base / 'shipped-models.json').write_text(json.dumps(original_models, indent=2))
    cfg['options']['disable_default_providers'] = True
    (work / 'crush.json').write_text(json.dumps(cfg))
    env = {'HOME': str(base / 'home'), 'PATH': '/usr/local/bin:/usr/bin:/bin',
           'TERM': 'xterm-256color', 'LANG': 'C.UTF-8', 'TMPDIR': str(base / 'tmp'),
           'CRUSH_GLOBAL_CONFIG': str(base / 'config'), 'CRUSH_GLOBAL_DATA': str(base / 'data'),
           'CRUSH_CACHE_DIR': str(base / 'cache'), 'CRUSH_SKILLS_DIR': str(base / 'skills'),
           'XDG_CONFIG_HOME': str(base / 'config'), 'XDG_DATA_HOME': str(base / 'data'),
           'XDG_CACHE_HOME': str(base / 'cache'), 'XDG_STATE_HOME': str(base / 'state'),
           'CRUSH_CLIENT_SERVER': 'false',
           'VERTRICE_CRUSH_SHELL_LSP': str(base / 'home/.local/bin/shell-lsp-oksh'),
           'CRUSH_DISABLE_METRICS': 'true', 'CRUSH_DISABLE_PROVIDER_AUTO_UPDATE': 'true',
           'HTTP_PROXY': f'http://127.0.0.1:{port}', 'HTTPS_PROXY': f'http://127.0.0.1:{port}',
           'NO_PROXY': '127.0.0.1,localhost'}
    command = [CRUSH, '--cwd', str(work), '--data-dir', str(base / 'project-data'),
               'run', '--quiet']
    p = subprocess.Popen(command, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, start_new_session=True)
    try:
        out, err = p.communicate(b'FIXTURE synthetic permission test. No project initialization.\n', timeout=40)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGTERM)
        try:
            out, err = p.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            out, err = p.communicate(timeout=5)
        raise RuntimeError('Fixture timed out: ' + case)
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait(timeout=5)
    (base / 'stdout').write_bytes(out)
    (base / 'stderr').write_bytes(err)
    db = sqlite3.connect(base / 'project-data/crush.db')
    evidence = {t: db.execute('select * from ' + t).fetchall() for t in ['sessions', 'messages']}
    # Entire fixture DB is synthetic. Real runs must instead allowlist fields.
    (base / 'database.json').write_text(json.dumps(evidence, indent=2))
    db.close()
    requests = [r['request'] for r in records if r['case'] == case]
    primary = [r for r in requests if r['model'] == 'fixture-main']
    assert primary, case
    system_text = '\n'.join(m.get('content', '') for m in primary[0]['messages']
                            if m.get('role') == 'system')
    assert guide.read_text().strip() in system_text, 'global workflow guide not loaded'
    assert project_context.read_text().strip() in system_text, 'project context not loaded'
    assert '<name>coding-workflow</name>' in system_text, 'process skill not discovered'
    assert str(skill_target) in system_text, 'process skill path not exposed'
    names = {t['function']['name'] for t in primary[0]['tools']}
    assert not names.intersection(cfg['options']['disabled_tools']), names
    assert p.returncode == 0, err.decode()
    assert len(evidence['sessions']) == 1
    if case == 'unattended':
        assert (work / 'sample.txt').read_text() == 'after\n'
        assert (work / 'shell.txt').read_text() == 'fixture'
    elif case == 'attended':
        assert (work / 'sample.txt').read_text() == 'before\n'
        assert (work / 'shell.txt').read_text() == 'fixture'
    else:
        assert (work / 'sample.txt').read_text() == 'before\n'
        assert not (work / 'shell.txt').exists()
    assert project_context.read_text() == 'PROJECT_CONTEXT_CHECK_7291: Preserve the synthetic sample.\n'
    assert len(db_users := [row for row in evidence['messages'] if row[2] == 'user']) == 1
    assert 'FIXTURE synthetic permission test' in db_users[0][3]
    assert any(prefix in json.dumps(m) for m in primary[0]['messages'] if m.get('role') == 'system')
    if case == 'research':
        assert any('edit' in json.dumps(m) and 'not found' in json.dumps(m).lower()
                   for r in primary for m in r['messages'] if m.get('role') == 'tool')
    assert {r['model'] for r in requests} == {'fixture-main', 'fixture-small'}
    assert all(r.get('max_tokens') == 1024 for r in primary)
    # Runtime rejection of a disabled tool, not merely absence from schema.
    if case != 'attended':
        assert any('question' in json.dumps(m) and 'not found' in json.dumps(m).lower()
                   for r in primary for m in r['messages'] if m.get('role') == 'tool')
    results.append({'case': case, 'shipped_models_verified': original_models,
                    'global_workflow_loaded': True, 'project_context_loaded': True,
                    'exit': p.returncode, 'exposed_tools': sorted(names),
                    'request_count': len(requests), 'passed': True})
    print(json.dumps(results[-1]), flush=True)
server.shutdown()
(root / 'requests.json').write_text(json.dumps(records, indent=2))
(root / 'results.json').write_text(json.dumps(results, indent=2))
