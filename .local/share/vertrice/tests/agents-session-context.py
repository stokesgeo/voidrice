import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[2] / 'vertrice-agents/adapters/crush/session-context.py'
SESSION = 'a8ebe012-98b9-461a-83c9-73329a42d24c'
LIMIT = 65536


class ContextTest(unittest.TestCase):
    def invoke(self, data, session=SESSION):
        env = {'PATH': '/usr/bin:/bin'}
        if session is not None:
            env['CRUSH_SESSION_ID'] = session
        with tempfile.TemporaryDirectory(prefix='asc-', dir='/tmp') as temporary:
            env['HOME'] = temporary
            result = subprocess.run([sys.executable, str(SCRIPT)], input=data, env=env,
                                    cwd=temporary, capture_output=True, timeout=5)
            self.assertEqual(list(Path(temporary).iterdir()), [])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b'')
        output = json.loads(result.stdout)
        self.assertTrue(set(output) <= {'context'}, output)
        return output

    def payload(self, **changes):
        payload = {'tool_name': 'bash', 'tool_input': {'command': 'vertrice-agents --help'},
                   'session_id': SESSION}
        payload.update(changes)
        return json.dumps(payload).encode()

    def test_valid(self):
        output = self.invoke(self.payload())
        self.assertIn('ACTOR=' + SESSION, output['context'])
        self.assertIn('PID ownership is unchecked', output['context'])
        self.assertIn('unsupported', output['context'])
        self.assertIn('does not set environment variables', output['context'])
        self.assertIn('authorize task mutations', output['context'])

    def test_malformed(self):
        for data in (b'', b'{', b'null', b'[]', b'1', b'"text"', b'\xff', b'{}{}',
                     b'[' * 2000 + b']' * 2000):
            with self.subTest(data=data[:30]):
                self.assertEqual(self.invoke(data), {})

    def test_unrelated(self):
        for change in ({'tool_name': 'view'}, {'tool_name': None}, {'tool_input': None},
                       {'tool_input': []}, {'tool_input': {'command': None}},
                       {'tool_input': {'command': 'vertrice-agents --help; touch forbidden'}},
                       {'tool_input': {'command': ' vertrice-agents --help'}},
                       {'tool_input': {'command': 'vertrice-agents --help\n'}},
                       {'tool_input': {'command': 'vertrice-agents task list'}}):
            with self.subTest(change=change):
                self.assertEqual(self.invoke(self.payload(**change)), {})

    def test_identity(self):
        for identity in (None, 1, [], '', 'not-a-uuid', SESSION.upper(),
                         '284df464-0ec1-453e-9dde-0c2916e3d0ea', SESSION.replace('-', '')):
            with self.subTest(identity=identity):
                self.assertEqual(self.invoke(self.payload(session_id=identity)), {})
        self.assertEqual(self.invoke(self.payload(), session=None), {})
        self.assertEqual(self.invoke(self.payload(), session='not-a-uuid'), {})
        self.assertEqual(self.invoke(self.payload(session_id='not-a-uuid'), session='not-a-uuid'), {})

    def test_size_boundary(self):
        data = self.payload()
        self.assertIn('context', self.invoke(data + b' ' * (LIMIT - len(data))))
        self.assertEqual(self.invoke(data + b' ' * (LIMIT + 1 - len(data))), {})
        self.assertEqual(self.invoke(b'x' * (LIMIT * 2)), {})


if __name__ == '__main__':
    unittest.main()
