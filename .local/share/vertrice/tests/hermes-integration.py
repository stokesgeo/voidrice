import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[4]
ASSETS = ROOT / '.local/share/openbsd/hermes'
PREPARE = runpy.run_path(str(ASSETS / 'prepare.py'))
LAUNCH = runpy.run_path(str(ASSETS / 'launch.py'))


class Integration(unittest.TestCase):
    def test_private_modes_and_links(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            LAUNCH['private'](root)
            root.chmod(0o755)
            with self.assertRaises(ValueError):
                LAUNCH['private'](root)
            root.chmod(0o700)
            link = root / 'link'
            link.symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                LAUNCH['private'](link)

    def test_config_missing_and_invalid(self):
        with tempfile.TemporaryDirectory() as raw, patch.dict(os.environ, {'XDG_CONFIG_HOME': raw}):
            with self.assertRaises(FileNotFoundError):
                LAUNCH['configuration']()
            folder = Path(raw) / 'vertrice'
            folder.mkdir()
            file = folder / 'hermes.toml'
            file.write_text('source = "/missing"\n')
            with self.assertRaises(ValueError):
                LAUNCH['configuration']()

    def test_launcher_environment_arguments_and_pm_refusal(self):
        with tempfile.TemporaryDirectory(prefix='hermes launcher ', dir=Path.home()) as raw:
            root = Path(raw)
            source, state, runtime = (root / name for name in ('source', 'state', 'runtime'))
            for folder in (source, state, runtime):
                folder.mkdir(mode=0o700)
            config = {'source': str(source), 'state': str(state), 'runtime': str(runtime),
                      'python': sys.executable, 'libraries': ['/usr/local/lib']}
            functions = LAUNCH['launch'].__globals__
            helpers = {'verify': lambda path: None}
            with patch.dict(functions, {'runpy': unittest.mock.Mock(run_path=lambda path: helpers)}), patch.dict(os.environ, {'HOME': str(root), 'OPENAI_API_KEY': 'synthetic-not-a-real-key', 'PYTHONPATH': '/untrusted', 'HERMES_TERMINAL_THEME_FILE': '/explicit/theme'}), patch('os.execve', side_effect=RuntimeError('exec witness')) as execute:
                with self.assertRaisesRegex(RuntimeError, 'exec witness'):
                    LAUNCH['launch'](config, ['--cli', 'argument with spaces'])
                binary, args, env = execute.call_args.args
                self.assertEqual(binary, sys.executable)
                self.assertEqual(args[-2:], ['--cli', 'argument with spaces'])
                self.assertEqual(env['HOME'], str(state))
                self.assertEqual(env['HERMES_TERMINAL_THEME_FILE'], '/explicit/theme')
                self.assertNotIn('OPENAI_API_KEY', env)
                self.assertNotIn('PYTHONPATH', env)
                self.assertEqual(env['LD_LIBRARY_PATH'], '/usr/local/lib')
                key = hashlib.sha256(str(source.resolve()).encode()).hexdigest()[:16]
                (state / 'installs' / key).mkdir(parents=True)
                execute.reset_mock()
                with self.assertRaisesRegex(ValueError, 'ownership is ambiguous'):
                    LAUNCH['launch'](config, [])
                execute.assert_not_called()

    def test_cache_validation_controls_prefix_and_failure_before_exec(self):
        with tempfile.TemporaryDirectory(prefix='hermes cache launch ', dir=Path.home()) as raw:
            root = Path(raw)
            for name in ('source', 'state', 'runtime'):
                (root / name).mkdir(mode=0o700)
            config = {key: str(root / key) for key in ('source', 'state', 'runtime')}
            config.update(python=sys.executable, libraries=['/usr/local/lib'], cache=str(root / 'cache'), cache_sha256='a' * 64)
            validate = unittest.mock.Mock(return_value='/validated/cache')
            functions = LAUNCH['launch'].__globals__
            with patch.dict(functions, {'runpy': unittest.mock.Mock(run_path=lambda path: {'validate': validate})}), patch('os.execve', side_effect=RuntimeError('exec witness')) as execute:
                with self.assertRaisesRegex(RuntimeError, 'exec witness'):
                    LAUNCH['launch'](config, [])
                self.assertIn('pycache_prefix=/validated/cache', execute.call_args.args[1])
                self.assertIn('-B', execute.call_args.args[1])
                self.assertEqual(execute.call_args.args[2]['PYTHONDONTWRITEBYTECODE'], '1')
                validate.assert_called_once()
                execute.reset_mock()
                validate.side_effect = ValueError('cache digest mismatch')
                with self.assertRaisesRegex(ValueError, 'cache digest mismatch'):
                    LAUNCH['launch'](config, [])
                execute.assert_not_called()

    def test_wrapper_ignores_python_startup_controls(self):
        with tempfile.TemporaryDirectory(prefix='hermes wrapper ') as raw:
            root = Path(raw)
            assets = root / '.local/share/openbsd/hermes'
            assets.mkdir(parents=True)
            sentinel = root / 'startup-ran'
            (root / 'sitecustomize.py').write_text('from pathlib import Path; Path(' + repr(str(sentinel)) + ').touch()\n')
            (assets / 'launch.py').write_text('import sys; raise SystemExit(23 if sys.argv[1:] == ["argument with spaces"] else 24)\n')
            env = dict(os.environ, HOME=str(root), PYTHONPATH=str(root), PYTHONHOME='/missing/python')
            result = subprocess.run(['/bin/sh', str(ROOT / '.local/bin/openbsd/hermes'), 'argument with spaces'], env=env, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 23, result.stderr)
            self.assertFalse(sentinel.exists())

    def test_profile_state_and_writable_library_refused(self):
        with tempfile.TemporaryDirectory(prefix='hermes trust ', dir=Path.home()) as raw:
            root = Path(raw)
            source, state, runtime = root / 'source', root / 'profiles/demo', root / 'runtime'
            for folder in (source, state, runtime):
                folder.mkdir(mode=0o700, parents=True)
            config = {'source': str(source), 'state': str(state), 'runtime': str(runtime),
                      'python': sys.executable, 'libraries': [str(root)]}
            helpers = {'verify': lambda path: None}
            with patch.dict(LAUNCH['launch'].__globals__, {'runpy': unittest.mock.Mock(run_path=lambda path: helpers)}), patch('os.execve') as execute:
                with self.assertRaisesRegex(ValueError, 'effective dependency root'):
                    LAUNCH['launch'](config, [])
                execute.assert_not_called()
            root.chmod(0o777)
            with self.assertRaisesRegex(ValueError, 'untrusted native library'):
                LAUNCH['library'](root)
            root.chmod(0o700)

    def test_manifest_rejects_links_hardlinks_and_nonregular_entries(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / 'original').write_text('bytes')
            os.link(root / 'original', root / 'hardlink')
            with self.assertRaises(ValueError):
                PREPARE['manifest'](root)
            (root / 'hardlink').unlink()
            (root / 'link').symlink_to(root / 'original')
            with self.assertRaises(ValueError):
                PREPARE['manifest'](root)
            (root / 'link').unlink()
            (root / 'directory-link').symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                PREPARE['manifest'](root)
            (root / 'directory-link').unlink()
            os.mkfifo(root / 'fifo')
            with self.assertRaises(ValueError):
                PREPARE['manifest'](root)

    def test_exact_runtime_profile_rejects_mixed_and_changed_trees(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            assets, source = root / 'assets', root / 'source'
            assets.mkdir()
            source.mkdir()
            (source / 'hermes').write_text('runtime\n')
            (source / 'uv.lock').write_text('locked\n')
            (source / 'tests').mkdir()
            (source / 'tests/inert').write_text('fixture\n')
            full = PREPARE['manifest'](source)
            runtime = {name: value for name, value in full.items() if name.split('/', 1)[0] not in PREPARE['INERT_DIRS']}
            for filename, values in [('source-manifest.json', full), ('runtime-manifest.json', runtime)]:
                (assets / filename).write_text(json.dumps(values))
            (assets / 'hermes.patch').write_text('fixture patch')
            pin = {'manifest_sha256': PREPARE['digest'](assets / 'source-manifest.json'),
                   'runtime_manifest_sha256': PREPARE['digest'](assets / 'runtime-manifest.json'),
                   'patch_sha256': PREPARE['digest'](assets / 'hermes.patch'),
                   'lock_sha256': PREPARE['digest'](source / 'uv.lock')}
            (assets / 'source.json').write_text(json.dumps(pin))
            with patch.dict(PREPARE['verify'].__globals__, {'ASSETS': assets}):
                self.assertEqual(PREPARE['verify'](source)['profile'], 'full')
                (source / 'tests/inert').unlink()
                self.assertEqual(PREPARE['verify'](source)['profile'], 'runtime')
                (source / 'tests/extra').write_text('unverified\n')
                with self.assertRaises(ValueError):
                    PREPARE['verify'](source)
                (source / 'tests/extra').unlink()
                (source / 'hermes').chmod(0o755)
                with self.assertRaises(ValueError):
                    PREPARE['verify'](source)

    def test_prepare_integrity_and_refusals(self):
        with tempfile.TemporaryDirectory(prefix='hermes source test ') as raw:
            root = Path(raw)
            upstream = root / 'upstream'
            upstream.mkdir()
            env = dict(os.environ, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null')
            def git(*args):
                return subprocess.check_output(['git', '-C', str(upstream), '-c', 'core.hooksPath=/dev/null', *args], env=env).decode().strip()
            git('init', '-q', '--template=')
            (upstream / 'uv.lock').write_text('locked\n')
            (upstream / 'hermes').write_text('old\n')
            (upstream / 'tests').mkdir()
            (upstream / 'tests/inert').write_text('fixture\n')
            git('add', '.')
            git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'fixture')
            commit = git('rev-parse', 'HEAD')
            git('remote', 'add', 'origin', 'https://example.invalid/fixture')
            assets = root / 'assets'
            assets.mkdir()
            (upstream / 'hermes').write_text('new\n')
            patch_bytes = subprocess.check_output(['git', '-C', str(upstream), 'diff'], env=env)
            (assets / 'hermes.patch').write_bytes(patch_bytes)
            (upstream / 'hermes').write_text('old\n')
            expected = root / 'expected'
            expected.mkdir()
            (expected / 'hermes').write_text('new\n')
            (expected / 'uv.lock').write_text('locked\n')
            (expected / 'tests').mkdir()
            (expected / 'tests/inert').write_text('fixture\n')
            (assets / 'source-manifest.json').write_text(json.dumps(PREPARE['manifest'](expected)))
            pin = {'commit': commit, 'upstream': 'https://example.invalid/fixture',
                   'patch_sha256': PREPARE['digest'](assets / 'hermes.patch'),
                   'manifest_sha256': PREPARE['digest'](assets / 'source-manifest.json'),
                   'lock_sha256': PREPARE['digest'](expected / 'uv.lock')}
            (assets / 'source.json').write_text(json.dumps(pin))
            functions = PREPARE['prepare'].__globals__
            outer = root / 'enclosing checkout'
            outer.mkdir(mode=0o700)
            outer.chmod(0o700)
            subprocess.run(['git', 'init', '-q', '--template=', str(outer)], env=env, check=True)
            with patch.dict(functions, {'ASSETS': assets}):
                destination = outer / 'prepared source'
                PREPARE['prepare'](str(upstream), str(destination))
                PREPARE['verify'](destination)
                self.assertEqual((destination / 'hermes').read_text(), 'new\n')
                runtime_manifest = {name: value for name, value in PREPARE['manifest'](expected).items()
                                    if name.split('/', 1)[0] not in PREPARE['INERT_DIRS']}
                (assets / 'runtime-manifest.json').write_text(json.dumps(runtime_manifest))
                pin['runtime_manifest_sha256'] = PREPARE['digest'](assets / 'runtime-manifest.json')
                (assets / 'source.json').write_text(json.dumps(pin))
                runtime_source = outer / 'runtime source'
                PREPARE['prepare'](str(upstream), str(runtime_source), runtime=True)
                self.assertEqual(PREPARE['verify'](runtime_source)['profile'], 'runtime')
                self.assertFalse((runtime_source / 'tests').exists())
                self.assertEqual(PREPARE['verify'](destination)['profile'], 'full')
                with self.assertRaises(ValueError):
                    PREPARE['prepare'](str(upstream), str(runtime_source), runtime=True)
                with self.assertRaises(ValueError):
                    PREPARE['prepare'](str(upstream), str(destination))
                (destination / 'hermes').write_text('tampered\n')
                with self.assertRaises(ValueError):
                    PREPARE['verify'](destination)
                (upstream / 'hermes').write_text('dirty\n')
                with self.assertRaises(ValueError):
                    PREPARE['prepare'](str(upstream), str(root / 'refused'))
                self.assertFalse((root / 'refused').exists())
                (assets / 'hermes.patch').write_text('tampered')
                with self.assertRaises(ValueError):
                    PREPARE['identity']()


if __name__ == '__main__':
    unittest.main()
