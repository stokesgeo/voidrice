import copy
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('retained', Path(__file__).with_name('retained.py'))
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


class RetainedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.source = self.base / 'source'
        self.source.mkdir()
        (self.source / 'opencode.mjs').write_bytes(b'entry\n')
        (self.source / 'opencode.mjs').chmod(0o700)
        (self.source / 'assets').mkdir(mode=0o700)
        (self.source / 'assets/native').write_bytes(b'native\n')
        (self.source / 'assets/native').chmod(0o755)
        (self.source / 'node_modules').mkdir(mode=0o755)
        (self.source / 'node_modules/pkg').mkdir()
        (self.source / 'node_modules/pkg/index.js').write_bytes(b'package\n')
        (self.source / 'ignored-profile').mkdir()
        (self.source / 'ignored-profile/token').write_bytes(b'never export')
        (self.source / 'bin').symlink_to('/nonexistent')
        self.launcher = self.base / 'launcher'
        self.launcher.write_bytes(b'#!/bin/sh\nexit 0\n')
        self.launcher.chmod(0o755)
        pins = copy.deepcopy(r.PINS)
        records = r.inventory(self.source)
        pins['treeSha256'] = r.digest(r.encoded(records))
        pins['entrySha256'] = records['opencode.mjs']['sha256']
        pins['launcherSha256'] = r.digest(self.launcher.read_bytes())
        self.pins = patch.object(r, 'PINS', pins)
        self.pins.start()
        self.addCleanup(self.pins.stop)
        self.artifact = self.base / 'artifact'
        self.home = self.base / 'home'
        for path in (self.home / '.local/lib/opencode', self.home / '.local/bin/openbsd',
                     self.home / '.local/share'):
            path.mkdir(parents=True, mode=0o700)
        self.destination = self.home / '.local/lib/opencode/2.3.0'

    def export(self):
        r.export(self.source, self.launcher, self.artifact)

    def test_roundtrip_modes_profile_and_publication(self):
        self.export()
        manifest = r.verify(self.artifact)
        self.assertFalse((self.artifact / 'bundle/ignored-profile').exists())
        self.assertFalse((self.artifact / 'bundle/bin').exists())
        with patch.object(r, 'runtime'):
            r.install(self.artifact, self.destination)
            r.profile(self.home)
            r.publish(self.artifact, self.home)
        self.assertEqual(r.inventory(self.destination), manifest['records'])
        launcher = self.home / '.local/bin/openbsd/opencode'
        self.assertEqual(launcher.read_bytes(), self.launcher.read_bytes())
        self.assertEqual(stat.S_IMODE(launcher.stat().st_mode), 0o755)
        base = self.home / '.local/share/opencode-openbsd'
        self.assertTrue(all(stat.S_IMODE(p.stat().st_mode) == 0o700 for p in base.rglob('*') if p.is_dir()))
        service = base / 'config/opencode/service.json'
        self.assertEqual(service.read_bytes(), b'{"disabled":true}\n')
        self.assertEqual(stat.S_IMODE(service.stat().st_mode), 0o600)
        self.assertEqual(len(list(base.rglob('*.json'))), 1)

    def test_collisions_preserve(self):
        self.export()
        with self.assertRaises(ValueError):
            self.export()
        with patch.object(r, 'runtime'):
            r.install(self.artifact, self.destination)
            with self.assertRaises(ValueError):
                r.install(self.artifact, self.destination)
            r.publish(self.artifact, self.home)
            with self.assertRaises(ValueError):
                r.publish(self.artifact, self.home)
        r.profile(self.home)
        service = self.home / '.local/share/opencode-openbsd/config/opencode/service.json'
        service.write_bytes(b'owner bytes')
        with self.assertRaises(ValueError):
            r.profile(self.home)
        self.assertEqual(service.read_bytes(), b'owner bytes')

    def test_paths_symlinks_hardlinks_fifo_modes(self):
        with self.assertRaises(ValueError):
            r.checked_path(str(self.base / 'anything/../escape'))
        alias = self.base / 'alias'
        alias.symlink_to(self.source)
        with self.assertRaises(ValueError):
            r.inventory(alias)
        path = self.source / 'assets/bad'
        path.symlink_to(self.launcher)
        with self.assertRaises(ValueError):
            r.inventory(self.source)
        path.unlink()
        os.link(self.launcher, path)
        with self.assertRaises(ValueError):
            r.inventory(self.source)
        path.unlink()
        os.mkfifo(path)
        with self.assertRaises(ValueError):
            r.inventory(self.source)
        path.unlink()
        (self.source / 'opencode.mjs').chmod(0o4700)
        with self.assertRaises(ValueError):
            r.inventory(self.source)

    def test_tamper_extra_and_traversal_manifest(self):
        self.export()
        path = self.artifact / 'bundle/assets/native'
        original = path.read_bytes()
        path.write_bytes(b'tampered')
        with self.assertRaises(ValueError):
            r.verify(self.artifact)
        path.write_bytes(original)
        (self.artifact / 'bundle/extra').write_bytes(b'extra')
        with self.assertRaises(ValueError):
            r.verify(self.artifact)
        (self.artifact / 'bundle/extra').unlink()
        manifest_path = self.artifact / 'manifest.json'
        manifest = json.loads(manifest_path.read_bytes())
        manifest['records']['../../escape'] = manifest['records']['opencode.mjs']
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):
            r.verify(self.artifact)
        self.assertFalse((self.base / 'escape').exists())

    def test_partial_cleanup_and_retry(self):
        sentinel = self.base / '.retained-unrelated'
        sentinel.mkdir()
        (sentinel / 'keep').write_text('keep')
        original = r.copy_tree

        def fail(source, target, records):
            target.mkdir()
            (target / 'partial').write_bytes(b'partial')
            raise OSError('injected copy failure')

        with patch.object(r, 'copy_tree', fail):
            with self.assertRaises(OSError):
                self.export()
        self.assertFalse(self.artifact.exists())
        self.assertEqual(list(self.base.glob('.retained-*')), [sentinel])
        self.export()
        with patch.object(r, 'runtime'), patch.object(r, 'copy_tree', fail):
            with self.assertRaises(OSError):
                r.install(self.artifact, self.destination)
        self.assertFalse(self.destination.exists())
        self.assertEqual(list(self.destination.parent.glob('.retained-*')), [])
        with patch.object(r, 'runtime'), patch.object(r, 'copy_tree', original):
            r.install(self.artifact, self.destination)
        self.assertEqual((sentinel / 'keep').read_text(), 'keep')

    def test_profile_symlink_and_permissions(self):
        base = self.home / '.local/share/opencode-openbsd'
        base.symlink_to(self.source)
        with self.assertRaises(ValueError):
            r.profile(self.home)
        base.unlink()
        base.mkdir(mode=0o755)
        base.chmod(0o755)  # Keep the unsafe fixture independent of the caller's umask.
        with self.assertRaises(ValueError):
            r.profile(self.home)

    def test_cli_rejects_unpinned_source(self):
        result = subprocess.run([sys.executable, str(Path(r.__file__)), 'export',
                                 '--source', str(self.source), '--launcher', str(self.launcher),
                                 '--destination', str(self.artifact)], capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b'tree pin mismatch', result.stderr)
        self.assertFalse(self.artifact.exists())

    def test_wrong_version_and_runtime_stop(self):
        self.export()
        with patch.object(r, 'runtime'):
            with self.assertRaises(ValueError):
                r.install(self.artifact, self.destination.with_name('2.4.0'))
        with patch.object(r, 'runtime', side_effect=ValueError('runtime mismatch')):
            with self.assertRaises(ValueError):
                r.install(self.artifact, self.destination)
        self.assertFalse(self.destination.exists())


if __name__ == '__main__':
    unittest.main()
