"""Opt-in native entrypoint qualification with a dummy loopback provider, not a sandbox."""

import argparse
import asyncio
import errno
import json
import importlib.util
import os
from pathlib import Path
import shlex
import signal
import sqlite3
import stat
import subprocess
import sys
import time
import traceback
from uuid import uuid4


def require(value, detail):
    if not value:
        raise AssertionError(detail)


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path, help='reconstructed Hermes source (read-only)')
    parser.add_argument('--fixtures', type=Path, help='full prepared source root containing tests/fakes; defaults to --source; never added to application PYTHONPATH')
    parser.add_argument('--cache', type=Path, help='optional validated application bytecode cache, requires --launcher and --cache-sha256')
    parser.add_argument('--cache-sha256', help='expected application cache digest; paired with --cache')
    parser.add_argument('--python', required=True, type=Path, help='PM-assembled native Python executable')
    parser.add_argument('--work', required=True, type=Path, help='NEW scratch child; parent must already exist; retained on failure and success')
    parser.add_argument('--library', action='append', default=[], type=Path, help='native library directory; repeat for an ordered array')
    parser.add_argument('--library-path', help='explicit colon-separated native library search path; alternative to --library')
    parser.add_argument('--launcher', type=Path, help='optional Vertrice launch.py entrypoint, run with --python and a scratch-only TOML configuration')
    parser.add_argument('--ready-timeout', type=float, default=120, help='hard gateway ensure budget in seconds (default 120; cold imports previously took 28 seconds)')
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    require(0 < args.ready_timeout <= 300, 'readiness budget must be in (0, 300]')
    require(not (args.library and args.library_path), 'choose --library or --library-path')
    require(bool(args.cache) == bool(args.cache_sha256), '--cache and --cache-sha256 must be paired')
    require(not args.cache or args.launcher, '--cache requires --launcher')
    if args.cache_sha256:
        require(len(args.cache_sha256) == 64 and all(c in '0123456789abcdef' for c in args.cache_sha256), 'cache digest must be lowercase SHA256')
    args.fixtures = args.fixtures or args.source
    for name in ('source', 'python', 'work', 'launcher', 'fixtures', 'cache'):
        path = getattr(args, name)
        if path is not None:
            require(path.is_absolute(), name + ' must be absolute')
    return args


def prepare(args):
    require(os.getuid() != 0 and os.getuid() == os.geteuid(), 'ordinary user required')
    require(args.source.is_dir() and (args.source / 'hermes').is_file(), 'source entrypoint missing')
    require(args.source.resolve() == args.source, 'source must be canonical without symlinks')
    require(os.access(args.python, os.X_OK), 'Python is not executable')
    require(args.work.parent.is_dir() and args.work.parent.resolve() == args.work.parent, 'scratch parent must exist without symlinks')
    require(not args.work.is_relative_to(args.source) and not args.source.is_relative_to(args.work), 'scratch and source must not overlap')
    libraries = args.library or [Path(item) for item in (args.library_path or '').split(':') if item]
    require(libraries, 'explicit --library or --library-path is required')
    for path in libraries:
        require(path.is_absolute() and path.is_dir() and ':' not in str(path), 'invalid native library directory')
    validate_fixtures(args)
    os.umask(0o077)
    args.work.mkdir(mode=0o700)
    for name in ('home', 'state', 'runtime', 'tmp', 'logs', 'config', 'cache', 'data'):
        (args.work / name).mkdir(mode=0o700)
    env = private_environment(args)
    if args.launcher:
        require(args.launcher.is_file(), 'launcher missing')
        folder = args.work / 'config' / 'vertrice'
        folder.mkdir(mode=0o700)
        config = dict(source=str(args.source), python=str(args.python), libraries=list(map(str, libraries)),
                      state=str(args.work / 'state'), runtime=str(args.work / 'runtime'))
        if args.cache:
            config.update(cache=str(args.cache), cache_sha256=args.cache_sha256)
        (folder / 'hermes.toml').write_text(''.join(key + ' = ' + json.dumps(value) + '\n' for key, value in config.items()))
    command = [str(args.python), '-I', '-B', str(Path(__file__).resolve()), *sys.argv[1:], '--worker']
    return supervise(command, env, args.work)


def validate_fixtures(args):
    root = args.fixtures
    require(root.is_absolute() and root.resolve() == root and root.is_dir(), 'fixtures must be a canonical absolute directory')
    require(not root.is_relative_to(args.work) and not args.work.is_relative_to(root), 'fixtures and scratch must be disjoint')
    require(not (root / '.env').exists() and not (root / '.env').is_symlink(), 'fixtures root must not contain .env credentials')
    fixture = root / 'tests' / 'fakes' / 'fake_llm_provider.py'
    require(fixture.is_file() and fixture.resolve() == fixture, 'exact fixture file missing or traverses symlinks')
    return fixture


def load_fixtures(args):
    fixture = validate_fixtures(args)
    sys.path.insert(0, str(args.source))
    name = '_hermes_native_fake_llm_provider'
    require(name not in sys.modules, 'fixture module already loaded')
    spec = importlib.util.spec_from_file_location(name, fixture)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    require(Path(module.__file__).resolve() == fixture, 'fixture origin mismatch')
    return module


def private_environment(args):
    libraries = args.library or [Path(item) for item in (args.library_path or '').split(':') if item]
    require(libraries, 'explicit native libraries required')
    for path in libraries:
        require(path.is_absolute() and path.is_dir() and ':' not in str(path), 'invalid native library directory')
    return dict(HOME=str(args.work / 'home'), HERMES_HOME=str(args.work / 'state'),
               HERMES_RUNTIME_DIR=str(args.work / 'runtime'), XDG_RUNTIME_DIR=str(args.work / 'runtime'),
               XDG_CONFIG_HOME=str(args.work / 'config'), XDG_CACHE_HOME=str(args.work / 'cache'),
               XDG_DATA_HOME=str(args.work / 'data'), TMPDIR=str(args.work / 'tmp'),
               PATH='/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin', SHELL='/usr/local/bin/bash',
               LANG='C.UTF-8', TERM='dumb', PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1',
               PYTHONPATH=str(args.source), LD_LIBRARY_PATH=':'.join(map(str, libraries)),
               HERMES_DISABLE_LAZY_INSTALLS='1', UV_OFFLINE='1', NO_PROXY='127.0.0.1,localhost',
               HF_HUB_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1', DO_NOT_TRACK='1')


class Cancelled(BaseException):
    pass


def cancel(signum, frame):
    raise Cancelled('cancelled by signal ' + str(signum))


def supervise(command, env, work, *, cancel_timeout=120, settle_timeout=5):
    process = None
    cancelled = None
    deadline = None

    def forward(signum, frame):
        nonlocal cancelled, deadline
        if cancelled is None:
            cancelled = signum
            deadline = time.monotonic() + cancel_timeout
            if process is not None and process.poll() is None:
                process.send_signal(signum)

    previous = {sig: signal.signal(sig, forward) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        process = subprocess.Popen(command, env=env, cwd=work, start_new_session=True)
        if cancelled is not None:
            process.send_signal(cancelled)
        while process.poll() is None:
            if deadline is not None and time.monotonic() >= deadline:
                raise RuntimeError('worker exceeded cancellation budget; PID ' + str(process.pid) + '; exact child settlement attempted; detached gateway cleanup remains unverified')
            time.sleep(.05)
        return 128 + cancelled if cancelled is not None else process.returncode
    finally:
        try:
            if process is not None:
                if process.poll() is None:
                    report = dict(worker_pid=process.pid, detached_gateway_cleanup='unverified',
                                  reason='supervisor had to settle its exact direct child', action='terminate')
                    try:
                        process.terminate()
                        try:
                            process.wait(timeout=settle_timeout)
                        except subprocess.TimeoutExpired:
                            report['action'] = 'terminate then kill'
                            process.kill()
                            process.wait(timeout=settle_timeout)
                        report['worker_returncode'] = process.returncode
                        report['worker_reaped'] = True
                    except BaseException:
                        report['worker_reaped'] = False
                        report['failure'] = traceback.format_exc()
                        raise
                    finally:
                        (work / 'supervisor-cleanup.json').write_text(json.dumps(report, indent=2) + '\n')
                        print('FAIL supervisor fallback: detached gateway cleanup unverified; see', work / 'supervisor-cleanup.json', flush=True)
                else:
                    process.wait(timeout=settle_timeout)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)


class Qualification:
    def __init__(self, args):
        import psutil
        self.psutil = psutil
        self.args = args
        self.home = args.work / 'state'
        self.started = time.time()
        self.owned = {}
        self.entrypoints = set()
        self.witnesses = {}
        self.gateway = None
        self.results = dict(status='running', checks=[], failures=[], timings={}, external_provider_calls='unmeasured',
                            inaccessible_candidate_observations=0, transient_einval_observations=0,
                            cancellation='SIGINT/SIGTERM forwarded with bounded cleanup; SIGKILL unsupported',
                            provider='configured dummy loopback; observed requests counted; external traffic unmeasured; not an OS sandbox',
                            prior_fixture='90-second readiness failure during heavy imports; not rerun or reclassified here',
                            shutdown_exit_code_note='null means detached gateway is not our waitable child; lifetime and private socket disappearance are asserted')
        self.command = ([str(args.python), '-B', str(args.launcher)] if args.launcher else
                        [str(args.python), '-B', str(args.source / 'hermes')])

    def record(self):
        (self.args.work / 'results.json').write_text(json.dumps(self.results, indent=2) + '\n')

    def passed(self, name):
        self.results['checks'].append(name)
        self.record()
        print('PASS', name, flush=True)

    def timeout_timing(self):
        try:
            require(self.results['timings']['timeout'] < 30, 'timeout recovery exceeded 30 seconds')
        except AssertionError as error:
            self.results['failures'].append(dict(check='timeout recovery total duration',
                                                 elapsed=self.results['timings']['timeout'],
                                                 limit_seconds=30, detail=str(error)))
            self.record()
            print('FAIL', str(error), flush=True)
        else:
            self.passed('timeout recovery total duration under 30 seconds')

    def complete(self):
        require(not self.results['failures'], self.results['failures'])
        self.results['status'] = 'passed'

    def alive(self, process):
        return process.is_running() and process.status() != self.psutil.STATUS_ZOMBIE

    def capture(self, force=False):
        started = time.monotonic()
        if not force and started - getattr(self, '_last_capture_finished', float('-inf')) < .5:
            self.results['capture_throttled_calls'] = self.results.get('capture_throttled_calls', 0) + 1
            self.results['capture_throttle_seconds'] = self.results.get('capture_throttle_seconds', 0.0) + time.monotonic() - started
            return
        if force:
            self.results['capture_forced_calls'] = self.results.get('capture_forced_calls', 0) + 1
        try:
            for process in self.psutil.process_iter(['pid', 'uids', 'create_time']):
                try:
                    if (process.pid != os.getpid() and process.info['uids'].real == os.getuid()
                            and process.info['create_time'] >= self.started
                            and process.environ().get('HERMES_HOME') == str(self.home)):
                        self.owned.setdefault(process.pid, process)
                except self.psutil.NoSuchProcess:
                    continue
                except self.psutil.AccessDenied:
                    self.results['inaccessible_candidate_observations'] = self.results.get('inaccessible_candidate_observations', 0) + 1
                    continue
                except OSError as error:
                    if error.errno != errno.EINVAL:
                        raise
                    self.results['inaccessible_candidate_observations'] = self.results.get('inaccessible_candidate_observations', 0) + 1
                    self.results['transient_einval_observations'] = self.results.get('transient_einval_observations', 0) + 1
                    continue
            for path in (self.home / 'timeout.pid', self.home / 'cancel.pid'):
                if path.exists() and path.name not in self.witnesses:
                    text = path.read_text().strip()
                    if text.isdigit():
                        process = self.owned.get(int(text))
                        if process is not None:
                            self.witnesses[path.name] = process
        finally:
            self._last_capture_finished = time.monotonic()
            elapsed = self._last_capture_finished - started
            self.results['capture_calls'] = self.results.get('capture_calls', 0) + 1
            self.results['capture_seconds'] = self.results.get('capture_seconds', 0.0) + elapsed
            self.results['capture_max_seconds'] = max(self.results.get('capture_max_seconds', 0.0), elapsed)


    def run(self, name, arguments, timeout, witness=None):
        started = time.monotonic()
        capture_seconds = self.results.get('capture_seconds', 0.0)
        capture_calls = self.results.get('capture_calls', 0)
        with (self.args.work / 'logs' / (name + '.log')).open('w') as log:
            process = subprocess.Popen(self.command + arguments, cwd=self.args.work, env=os.environ,
                                       stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
            self.owned[process.pid] = self.psutil.Process(process.pid)
            self.entrypoints.add(process.pid)
            try:
                while process.poll() is None:
                    self.capture()
                    require(time.monotonic() - started < timeout, name + ' exceeded hard deadline')
                    time.sleep(.05)
                self.capture(force=True)
                require(time.monotonic() - started < timeout, name + ' exceeded hard deadline')
            finally:
                self.results['timings'][name] = round(time.monotonic() - started, 3)
                self.results[name + '_capture_seconds'] = self.results.get('capture_seconds', 0.0) - capture_seconds
                self.results[name + '_capture_calls'] = self.results.get('capture_calls', 0) - capture_calls
                self.results[name + '_exit_code'] = process.poll()
                self.record()
            process.wait(timeout=1)
            require(process.returncode == 0, (name, process.returncode, 'see retained log'))
        if witness:
            require(witness in self.witnesses, witness + ': no live PID lifetime witnessed')
        return (self.args.work / 'logs' / (name + '.log')).read_text()

    def ensure(self, number):
        from gateway.control_socket import identify_gateway
        require(identify_gateway(self.home, timeout=1) is None, 'cold ensure unexpectedly found an owner')
        name = 'cold-ensure-' + str(number)
        self.run(name, ['gateway', 'ensure', '--json', '--timeout', str(self.args.ready_timeout)], self.args.ready_timeout + 15)
        descriptor = identify_gateway(self.home, timeout=1)
        require(descriptor and descriptor.get('state') == 'ready', ('not ready', descriptor))
        self.capture(force=True)
        self.gateway = self.owned.get(descriptor['pid'])
        require(self.gateway is not None and self.alive(self.gateway), 'gateway ownership/lifetime not witnessed')
        require(Path(descriptor['hermes_home']).resolve() == self.home, 'gateway home mismatch')
        self.passed(name + ' through actual native entrypoint')

    def stop(self):
        if self.gateway is None:
            return
        process = self.gateway
        require(self.alive(process), 'gateway exited before graceful shutdown')
        process.send_signal(signal.SIGINT)
        deadline = time.monotonic() + 25
        while self.alive(process) and time.monotonic() < deadline:
            self.capture()
            time.sleep(.1)
        require(not self.alive(process), 'gateway did not stop gracefully')
        code = process.wait(timeout=1)
        self.results.setdefault('gateway_shutdown_exit_codes', []).append(code)
        require(code in (0, None), ('gateway shutdown exit', code))
        from gateway.control_socket import identify_gateway
        require(identify_gateway(self.home, timeout=1) is None, 'stopped gateway still answers')
        self.gateway = None

    def chat(self, name, prompt, sid=None, witness=None):
        usage = self.home / (name + '-usage.json')
        command = ['--cli', '--yolo', '-z', prompt, '--usage-file', str(usage)]
        if sid:
            command += ['--resume', sid]
        output = self.run(name, command, 120, witness)
        return output, json.loads(usage.read_text())

    def tool_messages(self, server):
        return [message for request in server.main_requests() for message in request.get('messages', []) if message.get('role') == 'tool']

    async def interrupt(self, server, ToolCall, Text):
        from hermes_cli.gateway_client import connect_gateway
        path = self.home / 'cancel.pid'
        server.push(ToolCall('terminal', {'command': 'echo "$$" > ' + shlex.quote(str(path)) + '; exec sleep 60', 'timeout': 90}), Text('CANCEL_RECOVERED'))
        async with connect_gateway() as client:
            created = await client.rpc('session.create', request_id=str(uuid4()), source='cli', cwd=str(self.args.work), toolsets=['terminal'], yolo=True)
            sid = created['session_id']
            await client.rpc('prompt.submit', session_id=sid, submission_id=str(uuid4()), text='CANCEL_INPUT')
            deadline = time.monotonic() + 45
            while 'cancel.pid' not in self.witnesses and time.monotonic() < deadline:
                self.capture()
                await asyncio.sleep(.05)
            require('cancel.pid' in self.witnesses, 'terminal start witness missing')
            process = self.witnesses['cancel.pid']
            deadline = time.monotonic() + 5
            while self.alive(process) and 'sleep' not in process.name() and time.monotonic() < deadline:
                await asyncio.sleep(.05)
            require(self.alive(process) and 'sleep' in process.name(), 'witness is not executing sleep')
            state = await client.rpc('session.resume', session_id=sid, omit_messages=True)
            await client.rpc('session.interrupt', session_id=sid, execution_generation=state['execution_generation'])
            deadline = time.monotonic() + 35
            while time.monotonic() < deadline:
                state = await client.rpc('session.resume', session_id=sid, omit_messages=True)
                if not state['running'] and not any(item['status'] in {'queued', 'started'} for item in state['pending']):
                    break
                await asyncio.sleep(.2)
            require(not state['running'] and not any(item['status'] in {'queued', 'started'} for item in state['pending']), state)
            deadline = time.monotonic() + 5
            while self.alive(process) and time.monotonic() < deadline:
                await asyncio.sleep(.1)
            require(not self.alive(process), 'cancelled terminal child still executing')
            self.passed('session.interrupt settles turn and kills witnessed terminal child')
            return sid

    def exercise(self, server, Text, ToolCall):
        self.ensure(1)
        note = self.home / 'model-written.txt'
        server.push(ToolCall('terminal', {'command': 'printf OPENBSD_TOOL_MARKER'}), ToolCall('write_file', {'path': str(note), 'content': 'OPENBSD_FILE_MARKER\n'}), ToolCall('read_file', {'path': str(note)}), Text('TOOLS_FINISHED'))
        output, usage = self.chat('tools', 'INITIAL_HISTORY_MARKER: run the provided tool sequence')
        require('TOOLS_FINISHED' in output, output)
        require(note.read_bytes() == b'OPENBSD_FILE_MARKER\n', 'written file bytes differ')
        messages = str(self.tool_messages(server))
        require('OPENBSD_TOOL_MARKER' in messages and 'OPENBSD_FILE_MARKER' in messages, messages)
        sid = usage['session_id']
        self.passed('real terminal write_file read_file and returned tool bytes')
        self.stop()
        self.ensure(2)
        server.push(Text('RESUME_FINISHED'))
        output, resumed = self.chat('resume', 'FOLLOWUP_HISTORY_MARKER', sid)
        require(resumed['session_id'] == sid and 'RESUME_FINISHED' in output, output)
        history = str(server.main_requests()[-1]['messages'])
        require(all(marker in history for marker in ('INITIAL_HISTORY_MARKER', 'FOLLOWUP_HISTORY_MARKER', 'OPENBSD_FILE_MARKER')), history)
        self.passed('restart and same-session resume preserve tool history')
        path = self.home / 'timeout.pid'
        server.push(ToolCall('terminal', {'command': 'echo TIMEOUT_PARTIAL; echo "$$" > ' + shlex.quote(str(path)) + '; exec sleep 40', 'timeout': 2}), Text('TIMEOUT_RECOVERED'))
        output, _ = self.chat('timeout', 'Run the bounded timeout case', witness='timeout.pid')
        decoded = [json.loads(message['content']) for message in self.tool_messages(server)]
        require(any(item.get('exit_code') == 124 and 'TIMEOUT_PARTIAL' in item.get('output', '') for item in decoded), decoded)
        self.timeout_timing()
        require(not self.alive(self.witnesses['timeout.pid']), 'timeout child still executing')
        require('TIMEOUT_RECOVERED' in output, output)
        self.passed('terminal timeout preserves output returns control and cleans witnessed child')
        cancel_sid = asyncio.run(asyncio.wait_for(self.interrupt(server, ToolCall, Text), timeout=120))
        self.results['post_interrupt_dropped_responses'] = server.drop_unconsumed()
        self.record()
        server.push(ToolCall('terminal', {'command': 'printf POST_CANCEL_TERMINAL_OK'}), Text('POST_CANCEL_RESPONSE_OK'))
        boundary = len(server.main_requests())
        output, recovery = self.chat('cancel-recovery', 'UNIQUE_POST_CANCEL_PROMPT', cancel_sid)
        self.results['cancel_recovery_followup_needed'] = 'POST_CANCEL_RESPONSE_OK' not in output
        require(not self.results['cancel_recovery_followup_needed'], 'first post-cancel prompt did not produce expected response; see cancel-recovery.log')
        require(recovery['session_id'] == cancel_sid and 'POST_CANCEL_RESPONSE_OK' in output, output)
        requests = server.main_requests()[boundary:]
        require(requests and 'UNIQUE_POST_CANCEL_PROMPT' in str(requests), requests)
        require(any('POST_CANCEL_TERMINAL_OK' in message.get('content', '') for request in requests for message in request.get('messages', []) if message.get('role') == 'tool'), requests)
        self.passed('cancelled session completes fresh terminal tool and subsequent prompt')
        self.stop()
        self.passed('gateway graceful shutdown')
        with sqlite3.connect((self.home / 'state.db').as_uri() + '?mode=ro', uri=True) as database:
            require(database.execute('pragma integrity_check').fetchone() == ('ok',), 'DB integrity check failed')
            require(database.execute('select count(*) from messages').fetchone()[0] >= 8, 'persisted messages missing')
        self.passed('persisted multi-turn database integrity')

    def cleanup(self):
        errors = []
        deadline = time.monotonic() + 60

        def capture():
            try:
                self.capture(force=True)
            except Exception as error:
                errors.append('cleanup capture failed: ' + repr(error))

        def stop(process):
            try:
                if self.alive(process):
                    require(time.monotonic() < deadline, 'cleanup deadline exhausted')
                    process.terminate()
                    try:
                        process.wait(timeout=max(.01, min(5, deadline - time.monotonic())))
                    except self.psutil.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=max(.01, min(5, deadline - time.monotonic())))
                require(not self.alive(process), ('owned process survived', process.pid))
            except self.psutil.NoSuchProcess:
                pass
            except Exception as error:
                errors.append(str(error))

        capture()
        for pid in self.entrypoints:
            if pid in self.owned:
                stop(self.owned[pid])
        for round_number in range(2):
            capture()
            self.results['cleanup_rounds'] = round_number + 1
            for process in reversed(list(self.owned.values())):
                stop(process)
            if time.monotonic() >= deadline:
                errors.append('cleanup did not settle before deadline')
                break
        capture()
        for process in self.owned.values():
            try:
                if self.alive(process):
                    errors.append('cleanup did not settle: owned PID ' + str(process.pid))
            except self.psutil.NoSuchProcess:
                pass
            except Exception as error:
                errors.append(str(error))
        self.results['witnesses'] = {name: dict(pid=process.pid, create_time=process.create_time()) for name, process in self.witnesses.items()}
        self.results['cleanup_errors'] = errors
        require(not errors, errors)


def worker(args):
    require(os.getuid() != 0 and os.getuid() == os.geteuid(), 'ordinary user required')
    require(args.source.is_absolute() and args.source.resolve() == args.source, 'source must be canonical')
    require(not args.work.is_relative_to(args.source) and not args.source.is_relative_to(args.work), 'scratch/source overlap')
    require(dict(os.environ) == private_environment(args), 'worker environment differs from complete private allowlist')
    for path in (args.work, *(args.work / name for name in ('home', 'state', 'runtime', 'tmp', 'logs', 'config', 'cache', 'data'))):
        info = path.lstat()
        require(path.resolve() == path and stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
                and stat.S_IMODE(info.st_mode) == 0o700, 'worker directory must be canonical, owned and private: ' + str(path))
    os.umask(0o077)
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, cancel)
    fixture = load_fixtures(args)
    FakeLLMServer, Text, ToolCall, write_hermes_home = (fixture.FakeLLMServer, fixture.Text, fixture.ToolCall, fixture.write_hermes_home)
    test = Qualification(args)
    test.results['fixture_file'] = str(Path(fixture.__file__).resolve())
    test.results['application_source'] = str(args.source)
    try:
        with FakeLLMServer(default_text='RELIABILITY_OK', aux=lambda request: Text('RELIABILITY_OK'), api_key='loopback-only') as server:
            write_hermes_home(test.home, server.base_url, api_key='loopback-only', extra_config='gateway:\n  multiplex_profiles: false\nmodel_catalog:\n  enabled: false\nupdates:\n  check: false\nauxiliary:\n  title_generation:\n    enabled: false\ndatabase:\n  journal_mode: delete\n  synchronous: FULL\n')
            config = test.home / 'config.yaml'
            text = config.read_text()
            require(text.count('model:\n') == 1 and '  provider: custom\n' in text, 'unexpected fixture model configuration')
            config.write_text(text.replace('model:\n', 'model:\n  api_key: loopback-only\n', 1))
            os.environ.update(OPENAI_API_KEY='loopback-only', OPENAI_BASE_URL=server.base_url, CUSTOM_BASE_URL=server.base_url)
            try:
                test.exercise(server, Text, ToolCall)
                require(server.requests and all(record['auth'] == 'Bearer loopback-only' for record in server.requests), 'unexpected provider authorization')
                test.complete()
            finally:
                (args.work / 'provider-requests.json').write_text(json.dumps(server.requests, indent=2) + '\n')
                test.results['loopback_requests'] = len(server.requests)
    except BaseException:
        test.results['status'] = 'failed'
        test.results['failure'] = traceback.format_exc()
        raise
    finally:
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, signal.SIG_IGN)
        try:
            test.cleanup()
        except BaseException:
            test.results['status'] = 'failed'
            test.results['cleanup_failure'] = traceback.format_exc()
            raise
        finally:
            test.record()
            print('ARTIFACTS', args.work, flush=True)
    return 0


if __name__ == '__main__':
    options = arguments()
    sys.exit(worker(options) if options.worker else prepare(options))
