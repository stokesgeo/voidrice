#!/usr/bin/env python3
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[4]
ASSETS = ROOT / '.local/share/vertrice/crush'
CLEAN_PATH = '/usr/local/bin:/usr/bin:/bin'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(root):
    return {str(p.relative_to(root)): (p.lstat().st_mode, os.readlink(p) if p.is_symlink() else p.read_bytes() if p.is_file() else None)
            for p in root.rglob('*')}


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix='worker-runtime-')
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name).resolve()
        self.home = self.root / 'original home'
        self.profile = self.root / 'profile'
        self.work = self.root / 'workspace'
        self.assets = self.home / '.local/share/vertrice/crush'
        self.bin = self.home / '.local/bin'
        for directory in (self.assets, self.bin, self.profile / 'home', self.profile / 'data/crush', self.profile / 'state', self.work):
            directory.mkdir(parents=True, mode=0o700)
        for name in ('attended.json', 'unattended.json', 'research.json', 'worker-shell-check'):
            shutil.copyfile(ASSETS / name, self.assets / name)
        self.launcher = self.bin / 'vertrice-crush'
        shutil.copyfile(ROOT / '.local/bin/vertrice-crush', self.launcher)
        self.launcher.chmod(0o700)
        # Where the OpenBSD sparse checkout puts it, and the launcher asks.
        self.validator = validator = self.bin / 'openbsd/crush'
        validator.parent.mkdir(mode=0o700)
        shutil.copyfile(ROOT / '.local/bin/openbsd/crush', validator)
        validator.chmod(0o700)
        self.env = {'HOME': str(self.home), 'PATH': CLEAN_PATH, 'TERM': 'vt100',
                    'VERTRICE_CRUSH_PROFILE': str(self.profile),
                    'SECRET_SENTINEL': 'must-not-leak', 'OPENAI_API_KEY': 'must-not-leak',
                    'HTTPS_PROXY': 'must-not-leak', 'CRUSH_CLIENT_SERVER': 'true'}
        self.job = self.home / '.local/state/vertrice/crush-work/job'
        self.generation = self.home / '.local/share/vertrice-crush/generations/gen-fixture'
        self.generation.mkdir(parents=True, mode=0o700)
        self.generation.parent.parent.chmod(0o700)
        self.generation.parent.chmod(0o700)
        (self.generation.parent.parent / 'current').symlink_to('generations/gen-fixture')
        self.binary = self.generation / 'crush'
        self.fake(self.binary)
        identity = {'upstream': 'https://github.com/charmbracelet/crush', 'commit': 'a' * 40,
                    'patch_sha256': sha(b'fixture'), 'source_manifest_sha256': sha(b'manifest'),
                    'source_unchanged_after_acquisition': True}
        acquisition = json.dumps(identity).encode()
        (self.generation / 'acquisition.json').write_bytes(acquisition)
        notices = self.generation / 'notices'
        notices.mkdir(mode=0o700)
        notice_hashes = {}
        for name in ('LICENSE.md', 'vimbubble-LICENSE'):
            data = ('synthetic notice ' + name).encode()
            (notices / name).write_bytes(data)
            notice_hashes[name] = sha(data)
        receipt = {'schema': 1, 'source': identity, 'acquisition_sha256': sha(acquisition),
                   'binary_sha256': sha(self.binary.read_bytes()), 'notices': notice_hashes}
        (self.generation / 'installation.json').write_text(json.dumps(receipt))

    def fake(self, path, status=0):
        path.write_text('#!' + sys.executable + '\nimport json,os,sys\n' +
                        "print(json.dumps({'executable':sys.argv[0],'argv':sys.argv[1:],'env':dict(os.environ),'input':sys.stdin.read()}))\n" +
                        'sys.exit(' + str(status) + ')\n')
        path.chmod(0o700)

    def run_worker(self, runtime='packaged', resume=False):
        env = dict(self.env)
        if runtime is not None:
            env['VERTRICE_CRUSH_RUNTIME'] = runtime
        args = [str(self.launcher), 'unattended', str(self.work), 'job', '-']
        if resume:
            args.append('--resume')
        return subprocess.run(args, env=env, input='fixture task\n', text=True,
                              capture_output=True, timeout=5)

    def assert_child(self, result, executable, resume=False):
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output['executable'], str(executable))
        self.assertEqual(output['argv'], ['--cwd', str(self.work), '--data-dir', str(self.job / 'data')] +
                         (['--continue'] if resume else []) + ['run', '--quiet'])
        self.assertEqual(output['input'], 'fixture task\n')
        env = output['env']
        self.assertEqual(env['HOME'], str(self.profile / 'home'))
        self.assertEqual(env['PATH'], str(self.job / 'bin') + ':' + CLEAN_PATH)
        self.assertEqual(env['VERTRICE_CRUSH_SHELL_LSP'], str(self.bin / 'shell-lsp-oksh'))
        self.assertEqual(env['CRUSH_CLIENT_SERVER'], 'false')
        for name in ('SECRET_SENTINEL', 'OPENAI_API_KEY', 'HTTPS_PROXY', 'VERTRICE_CRUSH_RUNTIME', 'VERTRICE_CRUSH_PROFILE'):
            self.assertNotIn(name, env)
        self.assertFalse((self.job / 'lock').exists())

    def assert_rejected_unchanged(self, runtime, resume=False):
        before = snapshot(self.root)
        result = self.run_worker(runtime, resume)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(result.stdout, '')
        self.assertEqual(snapshot(self.root), before)
        return result

    def substitute_system(self):
        fake = self.root / 'system crush'
        self.fake(fake)
        source = self.launcher.read_text()
        literal = 'system) executable=/usr/local/bin/crush ;;'
        self.assertEqual(source.count(literal), 1)
        self.launcher.write_text(source.replace(literal, 'system) executable="' + str(fake) + '" ;;'))
        return fake

    def test_packaged_fresh_and_resume(self):
        self.assert_child(self.run_worker(), self.binary)
        self.assertEqual((self.job / 'runtime').read_text(), 'packaged\n')
        self.assert_child(self.run_worker(resume=True), self.binary, resume=True)

    def test_default_and_explicit_system(self):
        fake = self.substitute_system()
        self.validator.unlink()
        self.binary.unlink()
        self.assert_child(self.run_worker(None), fake)
        self.assertEqual((self.job / 'runtime').read_text(), 'system\n')
        self.assert_child(self.run_worker('system', resume=True), fake, resume=True)

    def test_invalid_and_empty_runtime(self):
        for mode in ('', 'invalid'):
            with self.subTest(mode=mode):
                result = self.assert_rejected_unchanged(mode)
                self.assertIn('must be system or packaged', result.stderr)
                self.assertFalse(self.job.parent.exists())
                self.assertFalse((self.work / 'crush.json').exists())

    def test_packaged_missing_corrupt_and_validator_no_fallback(self):
        self.substitute_system()
        original = self.binary.read_bytes()
        for failure in ('corrupt', 'missing', 'validator'):
            with self.subTest(failure=failure):
                if failure == 'corrupt':
                    self.binary.write_bytes(original + b'\n')
                elif failure == 'missing':
                    self.binary.unlink()
                else:
                    self.validator.unlink()
                result = self.assert_rejected_unchanged('packaged')
                self.assertIn('no fallback', result.stderr)
                self.assertFalse(self.job.parent.exists())
                self.assertFalse((self.work / 'crush.json').exists())
                self.binary.write_bytes(original)
                self.binary.chmod(0o700)

    def test_runtime_changes_both_directions_and_legacy_reject(self):
        fake = self.substitute_system()
        self.assert_child(self.run_worker('system'), fake)
        self.assert_rejected_unchanged('packaged', resume=True)
        (self.job / 'runtime').write_text('packaged\n')
        self.assert_rejected_unchanged('system', resume=True)
        (self.job / 'runtime').unlink()
        for mode in ('system', 'packaged'):
            result = self.assert_rejected_unchanged(mode, resume=True)
            self.assertIn('saved runtime missing', result.stderr)
        metadata = self.root / 'runtime-metadata'
        metadata.write_text('system\n')
        (self.job / 'runtime').symlink_to(metadata)
        result = self.assert_rejected_unchanged('system', resume=True)
        self.assertIn('saved runtime missing', result.stderr)

    def test_invalid_and_empty_validator_output_before_job_creation(self):
        validator = self.validator
        for output in ('', 'relative/executable'):
            with self.subTest(output=output):
                validator.write_text('#!/bin/sh\nprintf "%s\\n" ' + repr(output) + '\n')
                self.assert_rejected_unchanged('packaged')
                self.assertFalse(self.job.parent.exists())
                self.assertFalse((self.work / 'crush.json').exists())

    def test_corrupt_packaged_resume_rejects_without_mutation(self):
        self.assert_child(self.run_worker(), self.binary)
        self.binary.write_bytes(self.binary.read_bytes() + b'\n')
        self.assert_rejected_unchanged('packaged', resume=True)

    def test_shell_check_forwards_literal_paths_and_status(self):
        candidate = self.bin / 'candidate ; $HOME'
        self.fake(candidate, 23)
        args = ['a b.sh', '$(touch unwanted)', '--literal=*', '']
        env = dict(self.env, VERTRICE_CRUSH_SHELL_LSP=str(candidate))
        result = subprocess.run(['/bin/sh', str(self.assets / 'worker-shell-check'), *args],
                                env=env, cwd=self.root, input='', text=True, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 23, result.stderr)
        self.assertEqual(json.loads(result.stdout)['argv'], ['check', '-f', 'gcc', *args])
        self.assertFalse((self.root / 'unwanted').exists())


if __name__ == '__main__':
    if os.getuid() == 0:
        raise SystemExit('tests require an ordinary user')
    unittest.main()
