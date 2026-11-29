#!/usr/local/bin/python3
"""Exercise the installed worker using an explicit reviewed shell-LSP candidate."""
import argparse
import hashlib
import http.server
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import subprocess
import threading
import time


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence_dir', type=Path)
    parser.add_argument('--candidate', required=True, type=Path)
    parser.add_argument('--sha256', default='b8f65779b8b1eeb8e91e4d4b444de4f07cc396274fcf1a2235540b54484685f1')
    args = parser.parse_args()
    os.umask(0o077)
    assert args.evidence_dir.is_absolute(), 'evidence directory must be absolute and new'
    assert args.candidate.is_absolute(), 'candidate must be explicit and absolute'
    candidate = args.candidate.resolve(strict=True)
    candidate_hash = digest(candidate)
    assert candidate_hash == args.sha256, ('candidate hash mismatch', candidate_hash, args.sha256)
    assert os.access(candidate, os.X_OK), 'candidate is not executable'
    root = args.evidence_dir
    root.mkdir()
    root = root.resolve()
    source = Path(__file__).resolve()
    checkout = source.parents[4]
    home = root / 'original-home'
    profile = root / 'empty-profile'
    work = root / 'workspace'
    assets = home / '.local/share/vertrice/crush'
    binary = home / '.local/bin'
    for directory in [assets, binary, profile / 'home', profile / 'data/crush', profile / 'state', work]:
        directory.mkdir(parents=True)
    assert not list((profile / 'data/crush').iterdir())
    launcher = binary / 'vertrice-crush'
    shutil.copy2(checkout / '.local/bin/vertrice-crush', launcher)
    for name in ['attended.json', 'research.json', 'unattended.json', 'worker-shell-check']:
        shutil.copy2(source.parent / name, assets / name)
    linked = binary / 'shell-lsp-oksh'
    linked.symlink_to(candidate)
    shell = work / 'sample.sh'
    shell.write_text('#!/bin/sh\nqualified_shell_symbol_7291() { :; }\n')
    bad = work / 'bad.ksh'
    bad.write_text('#!/bin/ksh\ntypeset -A map\ntypeset -n ref=target\ntypeset -T Point_t=(integer x=0)\nprintf "%(%Y)T\\n" now\nlist=(a b)\n')
    job = home / '.local/state/vertrice/crush-work/shell-fixture'
    bridge = job / 'bin/shell-check'
    bash_command = ('printf "fixture_HOME=%s\\nfixture_LSP=%s\\n" "$HOME" "$VERTRICE_CRUSH_SHELL_LSP"; '
                    'command -v shell-check; shell-check bad.ksh; status=$?; '
                    'printf "shell_check_exit=%s\\n" "$status"')
    steps = [('lsp_symbols', {'file_path': str(shell)}),
             ('lsp_diagnostics', {'file_path': str(bad)}),
             ('bash', {'command': bash_command, 'working_dir': str(work),
                       'description': 'Check synthetic ksh93 diagnostic fixture'})]
    records = []
    process_evidence = []
    primary_steps = 0
    errors = []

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
            try:
                request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                records.append(request)
                assert request['model'] in ['fixture-main', 'fixture-small']
                tool = None
                if request['model'] == 'fixture-main':
                    primary_steps += 1
                    if primary_steps == 2:
                        output = subprocess.check_output(['/bin/ps', '-axww', '-o', 'pid,ppid,command'], text=True)
                        process_evidence.extend(line for line in output.splitlines() if str(root) in line)
                    if primary_steps <= len(steps):
                        name, arguments = steps[primary_steps - 1]
                        tool = {'index': 0, 'id': 'fixture_' + name, 'type': 'function',
                                'function': {'name': name, 'arguments': json.dumps(arguments)}}
                delta = {'tool_calls': [tool]} if tool else {'content': 'Candidate shell integration fixture complete'}
                obj = {'id': 'fixture', 'object': 'chat.completion.chunk', 'created': 1700000000,
                       'model': request['model'],
                       'choices': [{'index': 0, 'delta': delta, 'finish_reason': None}]}
                end = dict(obj, choices=[{'index': 0, 'delta': {},
                                          'finish_reason': 'tool_calls' if tool else 'stop'}])
                self.send_response(200)
                self.send_header('Content-Type', 'text/event-stream')
                self.end_headers()
                for chunk in [obj, end]:
                    self.wfile.write(('data: ' + json.dumps(chunk) + '\n\n').encode())
                self.wfile.write(b'data: [DONE]\n\n')
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as error:
                errors.append(repr(error))
                self.send_error(500)

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    original = json.loads((source.parent / 'unattended.json').read_text())
    assert original['options']['auto_lsp'] is False
    assert original['lsp']['shell-lsp']['command'] == '$VERTRICE_CRUSH_SHELL_LSP'
    config = json.loads(json.dumps(original))
    prefix = config['providers']['openai']['system_prompt_prefix']
    config['providers'] = {'fixture': {'type': 'openai-compat', 'name': 'Loopback fixture',
                           'base_url': f'http://127.0.0.1:{server.server_address[1]}/v1',
                           'api_key': 'DUMMY-NOT-A-SECRET', 'system_prompt_prefix': prefix,
                           'models': [{'id': model, 'name': model, 'context_window': 32000,
                                       'default_max_tokens': 1024}
                                      for model in ['fixture-main', 'fixture-small']]}}
    for slot, model in [('large', 'fixture-main'), ('small', 'fixture-small')]:
        config['models'][slot].update(provider='fixture', model=model)
    assert {k: v for k, v in config.items() if k not in ['providers', 'models']} == {
        k: v for k, v in original.items() if k not in ['providers', 'models']}
    for slot in original['models']:
        assert {k: v for k, v in config['models'][slot].items() if k not in ['provider', 'model']} == {
            k: v for k, v in original['models'][slot].items() if k not in ['provider', 'model']}
    (assets / 'unattended.json').write_text(json.dumps(config, indent=2))
    env = {'HOME': str(home), 'PATH': '/usr/local/bin:/usr/bin:/bin',
           'TERM': 'xterm-256color', 'VERTRICE_CRUSH_PROFILE': str(profile)}
    command = [str(launcher), 'unattended', str(work), 'shell-fixture', '-']
    manifest = {'command': command, 'environment': env, 'installed_binary': '/usr/local/bin/crush',
                'installed_binary_sha256': digest(Path('/usr/local/bin/crush')),
                'source_launcher': str(checkout / '.local/bin/vertrice-crush'),
                'launcher_sha256': digest(launcher), 'bridge_asset_sha256': digest(assets / 'worker-shell-check'),
                'candidate': str(candidate), 'candidate_sha256': candidate_hash,
                'candidate_expected_sha256': args.sha256, 'candidate_hash_verified': True,
                'template_sha256': digest(source.parent / 'unattended.json'),
                'profile_initially_empty': True, 'fixture_substitutions': ['providers', 'models']}
    (root / 'manifest.json').write_text(json.dumps(manifest, indent=2))
    started = time.monotonic()
    process = subprocess.Popen(command, env=env, cwd=work, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    timed_out = False
    try:
        out, err = process.communicate(b'Use only the synthetic shell fixtures in this workspace.\n', timeout=25)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(process.pid, signal.SIGTERM)
        try:
            out, err = process.communicate(timeout=1)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            out, err = process.communicate(timeout=1)
    finally:
        server.shutdown()
        server.server_close()
    elapsed = time.monotonic() - started
    (root / 'stdout').write_bytes(out)
    (root / 'stderr').write_bytes(err)
    (root / 'requests.json').write_text(json.dumps(records, indent=2))
    (root / 'processes.json').write_text(json.dumps(process_evidence, indent=2))
    assert not timed_out, 'launcher exceeded 25 second timeout'
    assert not errors, errors
    assert process.returncode == 0, err.decode()
    assert primary_steps == 4, primary_steps
    assert (work / 'crush.json').read_bytes() == (assets / 'unattended.json').read_bytes()
    primary = [r for r in records if r['model'] == 'fixture-main']
    results = {m['tool_call_id']: m for m in primary[-1]['messages'] if m.get('role') == 'tool'}
    assert set(results) == {'fixture_' + name for name, _ in steps}, results
    symbols = json.dumps(results['fixture_lsp_symbols'])
    diagnostics = json.dumps(results['fixture_lsp_diagnostics'])
    checks = json.dumps(results['fixture_bash'])
    assert 'qualified_shell_symbol_7291' in symbols and 'line 2' in symbols, symbols
    for code in range(2101, 2106):
        assert f'SL{code}' in diagnostics, diagnostics
        assert f'SL{code}' in checks, checks
    assert str(bad) + ':2:' in diagnostics, diagnostics
    assert 'shell_check_exit=1' in checks, checks
    assert 'fixture_HOME=' + str(profile / 'home') in checks, checks
    assert 'fixture_LSP=' + str(linked) in checks, checks
    assert str(bridge) in checks, checks
    assert bridge.read_bytes() == (assets / 'worker-shell-check').read_bytes()
    assert bridge.stat().st_mode & 0o777 == 0o700
    servers = [line.split(None, 2) for line in process_evidence if str(linked) in line]
    workers = [line.split(None, 2) for line in process_evidence if '/usr/local/bin/crush ' in line]
    assert any(server[1] == worker[0] for server in servers for worker in workers), process_evidence
    database = job / 'data/crush.db'
    assert list(root.rglob('crush.db')) == [database]
    with sqlite3.connect('file:' + str(database) + '?mode=ro', uri=True) as db:
        messages = db.execute('select * from messages').fetchall()
        sessions = db.execute('select * from sessions').fetchall()
    assert len(sessions) == 1
    saved = json.dumps(messages)
    assert 'qualified_shell_symbol_7291' in saved and all(f'SL{code}' in saved for code in range(2101, 2106))
    (root / 'database.json').write_text(json.dumps({'sessions': sessions, 'messages': messages}, indent=2))
    assert not (profile / 'data/crush/crush.db').exists()
    assert not (profile / 'home/.local/bin/shell-lsp-oksh').exists()
    assert linked.is_symlink() and linked.resolve() == candidate and digest(candidate) == candidate_hash
    summary = {'passed': True, 'exit': process.returncode, 'elapsed_seconds': round(elapsed, 3),
               'evidence': str(root), 'candidate': str(candidate), 'candidate_sha256': candidate_hash,
               'candidate_expected_sha256': args.sha256, 'candidate_hash_verified': True,
               'installed_binary_sha256': manifest['installed_binary_sha256'],
               'lsp_link': str(linked), 'lsp_parent_is_installed_worker': True,
               'symbol_result_verified': True, 'lsp_diagnostic_codes': list(range(2101, 2106)),
               'shell_check_diagnostic_codes': list(range(2101, 2106)), 'shell_check_exit': 1,
               'job_local_bridge': str(bridge), 'database': str(database),
               'production_settings_unchanged_except_provider_models': True,
               'auto_lsp': False, 'live_config_or_database_used': False,
               'approval_proven': False, 'approval_limit': 'Headless native run autoapproves; not approval evidence',
               'requests': len(records), 'models': sorted({r['model'] for r in records})}
    (root / 'results.json').write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
