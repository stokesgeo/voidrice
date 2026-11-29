import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[4]
MODULE = runpy.run_path(str(ROOT / '.local/share/openbsd/hermes/closure.py'))


class Closure(unittest.TestCase):
    def lock(self):
        return {'requires-python': '>=3.11', 'package': [
            {'name': 'hermes-agent', 'version': '1', 'source': {'virtual': '.'},
             'dependencies': [{'name': 'child', 'extra': ['feature']}],
             'dev-dependencies': {'test': [{'name': 'test-only'}]}},
            {'name': 'child', 'version': '2', 'source': {'registry': 'https://example.invalid'},
             'optional-dependencies': {'feature': [{'name': 'leaf'}]}},
            {'name': 'leaf', 'version': '3', 'source': {'registry': 'https://example.invalid'}},
            {'name': 'test-only', 'version': '4', 'source': {'registry': 'https://example.invalid'}}]}

    def test_transitive_extras_sources_and_explicit_groups(self):
        packages, extras = MODULE['selection'](self.lock(), ['test'], [])
        self.assertEqual(set(packages), {'child', 'leaf', 'test-only'})
        self.assertEqual(extras['child'], ['feature'])
        self.assertEqual(packages['child']['source'], {'registry': 'https://example.invalid'})
        packages, extras = MODULE['selection'](self.lock(), [], [])
        self.assertNotIn('test-only', packages)

    def test_interpreter_and_supported_marker_refusals(self):
        lock = self.lock()
        lock['requires-python'] = '<1'
        with self.assertRaisesRegex(ValueError, 'requires-python'):
            MODULE['selection'](lock, [], [])
        lock = self.lock()
        lock['supported-markers'] = ['python_version < "1"']
        with self.assertRaisesRegex(ValueError, 'supported environments'):
            MODULE['selection'](lock, [], [])
        with self.assertRaisesRegex(ValueError, 'unknown dependency group'):
            MODULE['selection'](self.lock(), ['missing'], [])

    def test_artifact_inventory_traversal_and_duplicates(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            lock = root / 'uv.lock'
            lock.write_text('requires-python = ">=3.11"\n[[package]]\nname="hermes-agent"\nversion="1"\nsource={virtual="."}\n')
            inventory = root / 'inventory.json'
            for rows in ([{'filename': '../escape'}], [{'filename': '/escape'}],
                         [{'filename': 'a\\b'}], [{'filename': 'a.whl'}, {'filename': 'a.whl'}]):
                inventory.write_text(json.dumps({'wheels': rows}))
                args = ['closure', '--lock', str(lock), '--wheelhouse', str(root),
                        '--artifacts', str(inventory), '--out', str(root / 'out')]
                with patch('sys.argv', args), self.assertRaises(ValueError):
                    MODULE['main']()
                self.assertFalse((root / 'out').exists())


if __name__ == '__main__':
    unittest.main()
