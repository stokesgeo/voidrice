import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest


MODULE = Path(__file__).resolve().parents[2] / 'openbsd/hermes/bytecode.py'
PYTHON = '/usr/local/bin/python3'


class BytecodeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='hermes-bytecode-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'source'
        self.runtime = self.root / 'runtime'
        self.out = self.root / 'bytecode'
        self.source.mkdir()
        subprocess.run([PYTHON, '-I', '-B', '-m', 'venv', '--without-pip', str(self.runtime)], check=True)
        self.python = str(self.runtime / 'bin/python3')
        self.module = runpy.run_path(str(MODULE))
        self.prepare = self.module['prepare']
        self.validate = self.module['validate']
        self.inventory = self.module['inventory']
        def verified_source(source):
            files = {name: item for name, item in self.inventory(source).items() if 'sha256' in item}
            return ({'source_manifest_sha256': self.module['identity'](files),
                     'source_profile': 'synthetic'}, files)
        self.prepare.__globals__['verify_source'] = verified_source
        version = subprocess.check_output([PYTHON, '-I', '-S', '-B', '-c',
                                          'import sys; print("%s.%s" % sys.version_info[:2])'], text=True).strip()
        self.site = self.runtime / 'lib' / ('python' + version) / 'site-packages'
        self.site.mkdir(parents=True, exist_ok=True)
        (self.source / 'example.py').write_text('VALUE = 42\n')
        (self.site / 'dependency.py').write_text('VALUE = 73\n')
        outside = self.root / 'external-stdlib'
        outside.mkdir()
        (outside / 'excluded.py').write_text('this is deliberately not valid Python\n')
        (self.runtime / 'lib' / 'stdlib').symlink_to(outside, target_is_directory=True)
        (self.runtime / 'unselected.py').write_text('also deliberately invalid Python\n')

    def bake(self):
        return self.prepare(self.source, self.python, self.runtime, self.out)

    def check(self, receipt):
        return self.validate(self.source, self.python, self.runtime, self.out, receipt)

    def test_compile_and_load_without_source_writes(self):
        before = self.inventory(self.source), self.inventory(self.runtime, links=True)
        receipt = self.bake()
        prefix = self.check(receipt)
        self.assertEqual(before, (self.inventory(self.source), self.inventory(self.runtime, links=True)))
        data = json.loads((self.out / 'receipt.json').read_bytes())
        self.assertEqual(data['compiled_files'], 2)
        self.assertEqual(len(list((self.out / 'cache').rglob('*.pyc'))), 2)
        code = 'import sys,importlib.machinery; importlib.machinery.SourceFileLoader.source_to_code = lambda *a, **kw: (_ for _ in ()).throw(AssertionError("unexpected source compilation")); assert sys.pycache_prefix == ' + repr(prefix) + '; sys.path[:0] = ' + repr([str(self.source), str(self.site)]) + '; import example,dependency; assert (example.VALUE,dependency.VALUE)==(42,73)'
        subprocess.run([self.python, '-I', '-S', '-B', '-X', 'pycache_prefix=' + prefix, '-c', code], check=True)
        self.check(receipt)

    def test_existing_output_preserved(self):
        self.out.mkdir()
        marker = self.out / 'keep'
        marker.write_bytes(b'untouched')
        with self.assertRaises(ValueError):
            self.bake()
        self.assertEqual(marker.read_bytes(), b'untouched')

    def test_cache_tamper_extra_and_symlink(self):
        receipt = self.bake()
        cache = next((self.out / 'cache').rglob('*.pyc'))
        saved = cache.read_bytes()
        cache.write_bytes(saved + b'changed')
        with self.assertRaises(ValueError):
            self.check(receipt)
        cache.write_bytes(saved)
        extra = self.out / 'cache' / 'extra'
        extra.write_bytes(b'extra')
        with self.assertRaises(ValueError):
            self.check(receipt)
        extra.unlink()
        extra.mkdir()
        with self.assertRaises(ValueError):
            self.check(receipt)
        extra.rmdir()
        cache.unlink()
        cache.symlink_to(self.source / 'example.py')
        with self.assertRaises(ValueError):
            self.check(receipt)

    def test_receipt_cannot_authorize_itself(self):
        receipt = self.bake()
        path = self.out / 'receipt.json'
        data = json.loads(path.read_bytes())
        data['cache'] = {}
        path.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            self.check(receipt)
        with self.assertRaises(ValueError):
            self.check(None)
        path.unlink()
        path.symlink_to(self.source / 'example.py')
        with self.assertRaises(ValueError):
            self.check(receipt)

    def test_source_runtime_and_interpreter_binding(self):
        receipt = self.bake()
        for path in (self.source / 'example.py', self.site / 'dependency.py'):
            saved = path.read_bytes()
            path.write_bytes(saved + b'\n')
            with self.assertRaises(ValueError):
                self.check(receipt)
            path.write_bytes(saved)
        original = self.prepare.__globals__['python_identity']
        self.prepare.__globals__['python_identity'] = lambda python: dict(original(python), sha256='0' * 64)
        with self.assertRaises(ValueError):
            self.check(receipt)

    def test_source_symlink_and_overlap_rejected(self):
        (self.source / 'linked.py').symlink_to(self.site / 'dependency.py')
        with self.assertRaises(ValueError):
            self.bake()
        self.assertFalse(self.out.exists())
        with self.assertRaises(ValueError):
            self.prepare(self.source, PYTHON, self.runtime, self.source / 'cache')

    def test_modified_startup_hooks_never_execute_during_validation(self):
        receipt = self.bake()
        sentinel = self.root / 'startup-leak'
        payload = 'import os; open(' + repr(str(sentinel)) + ', "w").write(os.environ.get("HERMES_SYNTHETIC_SECRET", "missing"))\n'
        saved = os.environ.get('HERMES_SYNTHETIC_SECRET')
        os.environ['HERMES_SYNTHETIC_SECRET'] = 'synthetic-credential-not-real'
        try:
            for name in ('hostile.pth', 'sitecustomize.py'):
                hook = self.site / name
                hook.write_text(payload)
                with self.assertRaises(ValueError):
                    self.check(receipt)
                self.assertFalse(sentinel.exists(), name + ' ran during cache validation')
                hook.unlink()
        finally:
            if saved is None:
                os.environ.pop('HERMES_SYNTHETIC_SECRET', None)
            else:
                os.environ['HERMES_SYNTHETIC_SECRET'] = saved

    def test_runtime_prefix_mismatch(self):
        with self.assertRaisesRegex(ValueError, 'sys.prefix'):
            self.prepare(self.source, PYTHON, self.runtime, self.out)
        self.assertFalse(self.out.exists())

    def test_runtime_import_symlink_rejected(self):
        (self.site / 'external.py').symlink_to(self.source / 'example.py')
        with self.assertRaisesRegex(ValueError, 'symlink within selected'):
            self.bake()
        self.assertFalse(self.out.exists())

    def test_fixture_excluded_but_selected_syntax_error_fails(self):
        fixtures = self.source / 'tests'
        fixtures.mkdir()
        (fixtures / 'bad.py').write_text('not valid python syntax !!!\n')
        scripts = self.source / 'scripts'
        scripts.mkdir()
        (scripts / 'bad.py').write_text('not valid python syntax !!!\n')
        skills = self.source / 'skills'
        skills.mkdir()
        (skills / 'selected.py').write_text('VALUE = 1\n')
        self.bake()
        receipt = json.loads((self.out / 'receipt.json').read_bytes())
        self.assertEqual(receipt['compiled_files'], 3)
        second = self.root / 'failed-bytecode'
        (self.source / 'example.py').write_text('not valid python syntax !!!\n')
        with self.assertRaises(subprocess.CalledProcessError):
            self.prepare(self.source, self.python, self.runtime, second)
        self.assertFalse((second / 'receipt.json').exists())
        self.assertTrue((self.out / 'receipt.json').is_file())

    def test_real_cli_rejects_unpinned_source_without_creating_output(self):
        result = subprocess.run([PYTHON, '-I', '-B', str(MODULE), 'prepare', '--source', str(self.source),
                                 '--python', PYTHON, '--runtime', str(self.runtime), '--out', str(self.out)],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('prepared source differs from pinned manifest', result.stderr)
        self.assertFalse(self.out.exists())


if __name__ == '__main__':
    unittest.main()
