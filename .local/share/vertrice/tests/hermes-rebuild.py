#!/usr/bin/env python3
"""Synthetic offline rebuild checks; no real dependency builds or installs."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import signal
import time
import threading
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile


ROOT = Path(__file__).resolve().parents[4]
SCRIPT = ROOT / '.local/share/openbsd/hermes/rebuild.py'
spec = importlib.util.spec_from_file_location('rebuild', SCRIPT)
rebuild = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rebuild)


class RebuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='hermes-rebuild-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.root.chmod(0o700)
        self.source = self.root / 'demo.tar.gz'
        self.archive([('demo-1/pyproject.toml', b'[build-system]\nrequires=[]\nbuild-backend="demo"\n'),
                      ('demo-1/demo.py', b'# benign synthetic source\n')])
        self.lock = self.root / 'uv.lock'
        self.lock.write_text('[[package]]\nname="demo"\nversion="1"\n[package.sdist]\nhash="sha256:' + rebuild.digest(self.source) + '"\n')
        self.python = self.root / 'python'
        self.python.write_text('qualified interpreter placeholder')
        self.pip = self.root / 'pip.whl'
        self.pip.write_text('qualified installer placeholder')
        inventories = {}
        for role in rebuild.ROLES:
            directory = self.root / role
            directory.mkdir()
            (directory / 'input').write_text(role)
            inventories[role] = {'path': str(directory), 'files': rebuild.snapshot(directory)}
        self.recipe = {
            'format': 1, 'lock': self.bound(self.lock), 'python': self.bound(self.python),
            'installer': self.bound(self.pip), 'inventories': inventories,
            'build_dependencies': {'packaging': '26.3'},
            'environment': {'PATH': '/usr/bin:/bin'},
            'packages': [{'name': 'demo', 'version': '1', 'sdist': self.bound(self.source), 'requires': []}],
        }

    def bound(self, path):
        return {'path': str(path), 'sha256': rebuild.digest(path)}

    def archive(self, members):
        with tarfile.open(self.source, 'w:gz') as stream:
            for name, value in members:
                member = tarfile.TarInfo(name)
                if value is None:
                    member.type = tarfile.SYMTYPE
                    member.linkname = '/tmp/escaped'
                    stream.addfile(member)
                else:
                    member.size = len(value)
                    stream.addfile(member, io.BytesIO(value))

    def test_exact_lock_and_input_bytes(self):
        rebuild.validate(self.recipe)
        self.source.write_bytes(b'not even a tar file')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            rebuild.validate(self.recipe)
        self.recipe['packages'][0]['sdist'] = self.bound(self.source)
        with self.assertRaisesRegex(ValueError, 'exact locked'):
            rebuild.validate(self.recipe)

    def test_inventory_mutation_and_environment_rejected(self):
        self.recipe['environment']['PIP_INDEX_URL'] = 'https://invalid.example'
        with self.assertRaisesRegex(ValueError, 'environment'):
            rebuild.validate(self.recipe)
        del self.recipe['environment']['PIP_INDEX_URL']
        (self.root / 'toolchain/input').write_text('changed')
        with self.assertRaisesRegex(ValueError, 'inventory'):
            rebuild.validate(self.recipe)

    def test_no_network_or_ambient_environment(self):
        with patch.dict(os.environ, {'PIP_INDEX_URL': 'https://invalid.example', 'PYTHONPATH': '/ambient'}):
            env = rebuild.environment(self.recipe, self.root)
        self.assertNotIn('PIP_INDEX_URL', env)
        self.assertNotIn('PYTHONPATH', env)
        self.assertEqual(env['PIP_NO_INDEX'], '1')
        self.assertEqual(env['CARGO_NET_OFFLINE'], 'true')
        self.assertEqual(env['PIP_CONFIG_FILE'], '/dev/null')

    def test_safe_extract_and_unsafe_members(self):
        source = rebuild.safe_extract(self.source, self.root / 'safe')
        self.assertEqual((source / 'demo.py').read_bytes(), b'# benign synthetic source\n')
        for index, member in enumerate(('../escape', '/absolute', 'demo-1/link', 'demo-1/../../escape')):
            self.archive([(member, None if member.endswith('/link') else b'bad')])
            destination = self.root / ('bad-' + str(index))
            with self.assertRaisesRegex(ValueError, 'unsafe'):
                rebuild.safe_extract(self.source, destination)
            self.assertFalse(destination.exists())

    def test_check_entrypoint_and_recipe_gate(self):
        path = self.root / 'recipe.json'
        path.write_text(json.dumps(self.recipe))
        command = [sys.executable, '-B', str(SCRIPT), '--recipe', str(path),
                   '--recipe-sha256', rebuild.digest(path), '--check']
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('PASS input hashes', result.stdout)
        command[command.index('--recipe-sha256') + 1] = '0' * 64
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('recipe checksum mismatch', result.stderr)

    def test_existing_output_never_reused(self):
        out = self.root / 'existing'
        out.mkdir()
        (out / 'owned').write_text('keep')
        with patch.object(rebuild.sys, 'platform', 'openbsd'):
            with self.assertRaises(FileExistsError):
                rebuild.build(self.recipe, out, 'recipe-hash')
        self.assertEqual((out / 'owned').read_text(), 'keep')

    def test_source_build_command_receipt_with_mocked_tools(self):
        out = self.root / 'fresh'
        calls = []

        def run(command, **kwargs):
            calls.append((command, kwargs))
            if 'wheel' not in command:
                return subprocess.CompletedProcess(command, 0)
            directory = Path(command[command.index('--wheel-dir') + 1])
            self.assertIn('--no-deps', command)
            self.assertIn('--no-build-isolation', command)
            self.assertIn('--no-index', command)
            self.assertTrue(Path(command[-1]).is_dir())
            with zipfile.ZipFile(directory / 'demo-1-py3-none-any.whl', 'w') as wheel:
                wheel.writestr('demo-1.dist-info/METADATA', 'Name: demo\nVersion: 1\n')
            return subprocess.CompletedProcess(command, 0)

        with patch.object(rebuild.sys, 'platform', 'openbsd'), patch.object(rebuild, 'run_offline', side_effect=run):
            result = rebuild.build(self.recipe, out, 'recipe-hash')
        self.assertEqual(len(calls), 2)
        self.assertEqual(result['wheels'][0]['sdist_sha256'], rebuild.digest(self.source))
        self.assertEqual(json.loads((out / 'receipt.json').read_text()), result)
        self.assertEqual(out.stat().st_mode & 0o777, 0o700)

    @unittest.skipUnless(sys.platform.startswith('openbsd'), 'requires native process groups')
    def test_timeout_and_cancel_settle_owned_descendants(self):
        sentinel = subprocess.Popen([sys.executable, '-I', '-B', '-c', 'import time; time.sleep(120)'])
        def settle_sentinel():
            if sentinel.poll() is None:
                sentinel.kill()
            sentinel.wait(timeout=5)
        self.addCleanup(settle_sentinel)
        for mode in ('timeout', 'cancel'):
            witness = self.root / (mode + '.json')
            grandchild = 'import time; time.sleep(60)'
            child = ('import os,subprocess,sys,time,json; '
                     'p=subprocess.Popen([sys.executable,"-I","-B","-c",sys.argv[2]]); '
                     'f=open(sys.argv[1]+".tmp","w"); '
                     'f.write(json.dumps([os.getpid(),p.pid,os.getpgrp(),os.getsid(0)])); '
                     'f.close(); os.replace(sys.argv[1]+".tmp",sys.argv[1]); '
                     'time.sleep(60)')
            parent = ('import subprocess,sys,time; '
                      'subprocess.Popen([sys.executable,"-I","-B","-c",sys.argv[1],sys.argv[2],sys.argv[3]]); '
                      'time.sleep(30)')
            command = [sys.executable, '-I', '-B', '-c', parent, child, str(witness), grandchild]
            timer = None
            real_popen = subprocess.Popen
            def spawn_ready(*args, **kwargs):
                process = real_popen(*args, **kwargs)
                communicate = process.communicate
                def when_ready(*communicate_args, **communicate_kwargs):
                    nonlocal timer
                    process.communicate = communicate
                    deadline = time.monotonic() + 15
                    while not witness.exists():
                        self.assertIsNone(process.poll(), 'wrapper exited before descendant readiness')
                        if time.monotonic() >= deadline:
                            self.fail(mode + ' descendant readiness exceeded 15 seconds')
                        time.sleep(0.01)
                    child_pid, grandchild_pid, group, session = json.loads(witness.read_text())
                    self.assertEqual((group, session), (process.pid, process.pid))
                    identities = []
                    for pid in (process.pid, child_pid, grandchild_pid):
                        probe = real_popen(['/bin/ps', '-o', 'pgid=,sess=', '-p', str(pid)],
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                        output, error = probe.communicate(timeout=5)
                        self.assertEqual(probe.returncode, 0, error)
                        identities.append(output.split())
                    self.assertEqual(identities[0][0], str(process.pid))
                    self.assertEqual(identities[1:], [identities[0], identities[0]])
                    if mode == 'cancel':
                        timer = threading.Timer(2, lambda: os.kill(os.getpid(), signal.SIGTERM))
                        timer.start()
                    return communicate(*communicate_args, **communicate_kwargs)
                process.communicate = when_ready
                return process
            try:
                expected = InterruptedError if mode == 'cancel' else subprocess.TimeoutExpired
                with patch.object(rebuild.subprocess, 'Popen', side_effect=spawn_ready):
                    with self.assertRaises(expected):
                        rebuild.run_offline(command, timeout=2 if mode == 'timeout' else 10)
            finally:
                if timer is not None:
                    timer.cancel()
                    timer.join()
            self.assertTrue(witness.exists(), mode + ' did not witness descendants')
            child_pid, grandchild_pid, group, session = json.loads(witness.read_text())
            self.assertEqual(group, session)
            for pid in (child_pid, grandchild_pid):
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline:
                    state = subprocess.run(['/bin/ps', '-o', 'stat=', '-p', str(pid)],
                                           capture_output=True, text=True, timeout=5).stdout.strip()
                    if not state or state.startswith('Z'):
                        break
                    time.sleep(0.05)
                else:
                    self.fail('descendant still executing after cleanup: ' + str(pid))
            self.assertIsNone(sentinel.poll(), 'unrelated sentinel was killed')
        sentinel.terminate()
        sentinel.wait(timeout=5)

    def test_staged_copy_is_hash_bound(self):
        directory = self.root / 'staged'
        directory.mkdir()
        bound = rebuild.stage_file(self.bound(self.source), directory, 'sdist.tar.gz')
        self.source.write_bytes(b'changed original')
        self.assertEqual(rebuild.digest(bound['path']), bound['sha256'])

    @unittest.skipUnless(sys.platform.startswith('openbsd'), 'requires OpenBSD pledge')
    def test_pledge_actually_denies_network_in_child(self):
        positive = rebuild.run_offline([sys.executable, '-I', '-B', '-c', 'print(123)'],
                                      capture_output=True, text=True, cwd=self.root)
        self.assertEqual(positive.returncode, 0, positive.stderr)
        self.assertEqual(positive.stdout.strip(), '123')
        probe = '''import errno,socket
for family in (socket.AF_INET, socket.AF_INET6, socket.AF_UNIX):
    try:
        sock = socket.socket(family)
    except OSError as error:
        assert error.errno == errno.ENOSYS, (family, error.errno)
    else:
        sock.close()
        raise AssertionError('socket capability unexpectedly available')
print('PASS all socket families denied with ENOSYS')
'''
        result = rebuild.run_offline([sys.executable, '-I', '-B', '-c', probe],
                                    capture_output=True, text=True, cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('PASS all socket families', result.stdout)
        nested_code = 'import subprocess,sys; r=subprocess.run([sys.executable,"-I","-B","-c",sys.argv[1]]); sys.exit(r.returncode)'
        nested = rebuild.run_offline([sys.executable, '-I', '-B', '-c', nested_code, probe],
                                    capture_output=True, text=True, cwd=self.root)
        self.assertEqual(nested.returncode, 0, nested.stderr)
        self.assertIn('PASS all socket families', nested.stdout)


if __name__ == '__main__':
    unittest.main()
