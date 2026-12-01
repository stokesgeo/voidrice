#!/usr/bin/env python3
"""The one-shot migrations (.local/share/openbsd/migrations): the runner runs
each step once and records it, retries a failed one, and stops on a retired
path without moving it; the Pi and agent-home steps move the old layouts and
say what they cannot. Everything happens in a throwaway HOME."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

MIGRATIONS = Path(__file__).resolve().parents[4] / '.local/share/openbsd/migrations'


class Migrations(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix='migrations-test-')
        self.home = Path(self.scratch.name)
        self.env = {'HOME': str(self.home), 'PATH': '/bin:/usr/bin', 'XDG_CONFIG_HOME': str(self.home / '.config'),
                    'XDG_DATA_HOME': str(self.home / '.local/share'), 'XDG_STATE_HOME': str(self.home / '.local/state'),
                    'XDG_CACHE_HOME': str(self.home / '.cache')}
        self.state = self.home / '.local/state/vertrice/migrations'
        self.notice = self.home / '.cache/vertrice/notices/migrate'

    def tearDown(self):
        self.scratch.cleanup()

    def run_in(self, steps):
        return subprocess.run([str(steps / 'run')], env=self.env, capture_output=True, text=True)

    def own_steps(self, steps, retired=''):
        """A migrations directory with the real runner and lib and the given steps."""
        d = self.home / 'm'
        d.mkdir()
        for name in ('run', 'lib'):
            shutil.copy(MIGRATIONS / name, d / name)
        (d / 'retired').write_text(retired)
        for name, body in steps.items():
            (d / name).write_text('#!/bin/sh\n' + body)
            (d / name).chmod(0o755)
        return d

    def test_fresh_machine_runs_every_step_and_changes_nothing(self):
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 0, r.stderr)
        steps = sorted(p.name for p in MIGRATIONS.iterdir() if p.name[:4].isdigit())
        self.assertEqual(self.state.read_text().split(), steps)
        self.assertFalse((self.home / '.config').exists(), 'created something on a fresh machine')

    def test_runs_once_in_name_order(self):
        log = self.home / 'log'
        d = self.own_steps({'2000-01-02-b': f'echo b >>{log}\n', '2000-01-01-a': f'echo a >>{log}\n'})
        self.assertEqual(self.run_in(d).returncode, 0)
        self.assertEqual(self.run_in(d).returncode, 0)
        self.assertEqual(log.read_text(), 'a\nb\n')

    def test_failed_step_stops_and_runs_again(self):
        flag = self.home / 'fail'
        flag.touch()
        log = self.home / 'log'
        d = self.own_steps({'2000-01-01-a': f'[ ! -e {flag} ] || exit 1\necho a >>{log}\n',
                            '2000-01-02-b': f'echo b >>{log}\n'})
        r = self.run_in(d)
        self.assertEqual(r.returncode, 1)
        self.assertIn('2000-01-01-a failed', r.stderr)
        self.assertIn('2000-01-01-a failed', self.notice.read_text())
        self.assertFalse(log.exists(), 'ran on past a failed step')
        flag.unlink()
        self.assertEqual(self.run_in(d).returncode, 0)
        self.assertEqual(log.read_text(), 'a\nb\n')
        self.assertFalse(self.notice.exists())

    def test_retired_path_breaks_loudly(self):
        (self.home / '.old/x').mkdir(parents=True)
        d = self.own_steps({'2000-01-01-a': 'exit 0\n'}, retired='# note\n~/.old\t~/.config/new\n')
        r = self.run_in(d)
        self.assertEqual(r.returncode, 1)
        line = '~/.old is retired; your files belong in ~/.config/new; move them and run vertrice-update again'
        self.assertEqual(r.stderr.strip(), line)
        self.assertEqual(self.notice.read_text().strip(), line)
        self.assertTrue((self.home / '.old/x').is_dir(), 'moved a retired path')
        self.assertFalse(self.state.exists() and self.state.read_text(), 'ran steps past a retired path')

    def test_pi_first_layout_moves(self):
        app = self.home / '.local/share/vertrice-pi'
        for d in ('profile', 'state/sessions/a', 'build-inputs/ro', 'preparations'):
            (app / d).mkdir(parents=True)
        (app / 'profile/auth.json').write_text('{"sign": "in"}')
        (app / 'profile/settings.json').write_text('{"theme": "old"}')
        (app / 'profile/AGENTS.md').write_text('copy')
        (app / 'state/sessions/a/s.jsonl').write_text('session')
        (app / 'build-inputs/ro').chmod(0o500)
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.home / '.config/pi/auth.json').read_text(), '{"sign": "in"}')
        self.assertEqual((self.home / '.config/pi/settings.json').read_text(), '{"theme": "old"}')
        self.assertEqual((self.home / '.local/share/pi/sessions/a/s.jsonl').read_text(), 'session')
        for gone in ('profile', 'state', 'build-inputs', 'preparations'):
            self.assertFalse((app / gone).exists(), gone)

    def test_pi_dot_pi_moves_and_goes(self):
        old = self.home / '.pi/agent'
        (old / 'sessions/b').mkdir(parents=True)
        (old / 'auth.json').write_text('{"a": 1}')
        (old / 'models.json').write_text('{}')
        (old / 'sessions/b/s.jsonl').write_text('s')
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.home / '.config/pi/auth.json').read_text(), '{"a": 1}')
        self.assertTrue((self.home / '.config/pi/models.json').exists())
        self.assertEqual((self.home / '.local/share/pi/sessions/b/s.jsonl').read_text(), 's')
        self.assertFalse((self.home / '.pi').exists(), '~/.pi left behind')

    def test_pi_leftover_is_named_and_retried(self):
        old = self.home / '.pi/agent'
        old.mkdir(parents=True)
        (old / 'auth.json').write_text('{}')
        (old / 'mystery').write_text('?')
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 1)
        self.assertIn('still holds: mystery', r.stderr)
        self.assertTrue((self.home / '.config/pi/auth.json').exists(), 'the known files still moved')
        (old / 'mystery').unlink()
        self.assertEqual(self.run_in(MIGRATIONS).returncode, 0)
        self.assertFalse((self.home / '.pi').exists())

    def test_both_places_is_the_owners_call(self):
        (self.home / '.pi/agent').mkdir(parents=True)
        (self.home / '.pi/agent/auth.json').write_text('old')
        (self.home / '.config/pi').mkdir(parents=True)
        (self.home / '.config/pi/auth.json').write_text('new')
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 1)
        self.assertIn('both', r.stderr)
        self.assertEqual((self.home / '.config/pi/auth.json').read_text(), 'new', 'overwrote the new place')
        self.assertEqual((self.home / '.pi/agent/auth.json').read_text(), 'old', 'removed the old one')

    def test_agent_home_moves_records_and_state(self):
        old = self.home / '.agents'
        for d in ('streams/s', 'decisions', 'daybook', 'loops', 'reports', 'memory', 'archive',
                  'tasks', 'plans', 'handoffs', 'sessions/opencode', 'skills/naming'):
            (old / d).mkdir(parents=True)
        (old / 'streams/s/brief.md').write_text('brief')
        (old / 'archive/a.md').write_text('a')
        (old / 'tasks/t.md').write_text('task')
        (old / 'USER.md').write_text('me')
        (old / '.gitignore').write_text('*')
        (old / 'skills/README.md').write_text('seed')
        (old / 'sessions/opencode/s.json').write_text('s')
        (self.home / '.local/share/vertrice-work/tasks').mkdir(parents=True)
        (self.home / '.local/share/vertrice-work/tasks/w.md').write_text('w')
        for name in ('AGENTS.md', 'VALUES.md', 'skills/naming/SKILL.md'):
            (old / name).write_text(name)
        viceroy = self.home / '.local/state/vertrice'
        viceroy.mkdir(parents=True)
        (viceroy / 'viceroy.md').write_text('log')
        (viceroy / 'viceroy-clashes.md').write_text('clashes')
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 0, r.stderr)
        data = self.home / '.local/share/agents'
        state = self.home / '.local/state/agents'
        self.assertEqual((data / 'streams/s/brief.md').read_text(), 'brief')
        self.assertEqual((data / 'archive/a.md').read_text(), 'a')
        for d in ('decisions', 'daybook', 'loops', 'reports', 'memory'):
            self.assertTrue((data / d).is_dir(), d)
        store = data / 'archive/old-store'
        self.assertEqual((store / 'tasks/t.md').read_text(), 'task')
        self.assertEqual((store / 'USER.md').read_text(), 'me')
        self.assertEqual((store / '.gitignore').read_text(), '*')
        self.assertEqual((store / 'skills-README.md').read_text(), 'seed')
        self.assertEqual((store / 'vertrice-work/tasks/w.md').read_text(), 'w')
        self.assertFalse((self.home / '.local/share/vertrice-work').exists())
        self.assertTrue((store / 'plans').is_dir() and (store / 'handoffs').is_dir())
        self.assertEqual((state / 'sessions/opencode/s.json').read_text(), 's')
        self.assertEqual((state / 'viceroy/viceroy.md').read_text(), 'log')
        self.assertEqual((state / 'viceroy/viceroy-clashes.md').read_text(), 'clashes')
        self.assertEqual(sorted(p.name for p in old.iterdir()), ['AGENTS.md', 'VALUES.md', 'skills'])
        self.assertEqual(sorted(p.name for p in (old / 'skills').iterdir()), ['naming'])
        self.assertEqual(data.stat().st_mode & 0o777, 0o700)
        self.assertEqual(state.stat().st_mode & 0o777, 0o700)

    def test_agent_home_never_overwrites(self):
        (self.home / '.agents/streams').mkdir(parents=True)
        (self.home / '.agents/streams/old.md').write_text('old')
        (self.home / '.local/share/agents/streams').mkdir(parents=True)
        (self.home / '.local/share/agents/streams/new.md').write_text('new')
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 1)
        self.assertIn(f'both {self.home}/.agents/streams and {self.home}/.local/share/agents/streams exist', r.stderr)
        self.assertEqual((self.home / '.agents/streams/old.md').read_text(), 'old')
        self.assertEqual((self.home / '.local/share/agents/streams/new.md').read_text(), 'new')
        self.assertNotIn('2026-11-30-agent-home', self.state.read_text())


if __name__ == '__main__':
    unittest.main()
