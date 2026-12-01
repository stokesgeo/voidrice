#!/usr/bin/env python3
"""vertrice-crush-setup with stub git, go and check.py: what it selects,
keeps and reports. Nothing is fetched or built."""
import datetime
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

SETUP = Path(__file__).resolve().parents[4] / '.local/bin/openbsd/vertrice-crush-setup'

GIT = r'''#!/bin/sh
echo "git $*" >>"$LOG"
case $1 in
clone) for d; do :; done; mkdir -p "$d/third_party/vimbubble"
	echo FSL >"$d/LICENSE.md"; echo MIT >"$d/third_party/vimbubble/LICENSE" ;;
-C) case $3 in
	rev-parse) echo 0123456789012345678901234567890123456789 ;;
	apply) [ ! -e "$STATE/fail-apply" ] ;;
	esac ;;
esac
'''
GO = r'''#!/bin/sh
echo "go $1" >>"$LOG"
case $1 in
test) mkdir -p "$HOME/modules/m"; chmod 555 "$HOME/modules/m" "$HOME/modules"  # as Go leaves its cache
	[ ! -e "$STATE/fail-test" ] ;;
build) while [ "$1" != -o ]; do shift; done
	printf '#!/bin/sh\necho crush\n' >"$2"; chmod +x "$2" ;;
esac
'''
CHECK = 'import os, sys\nsys.exit(1 if os.path.exists(os.environ["STATE"] + "/fail-check") else 0)\n'


class Setup(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix='crush-setup-test-')
        self.home = Path(self.scratch.name)
        self.state = self.home / 'state'
        bin_ = self.home / 'bin'
        for d in (self.state, bin_, self.home / '.local/share/openbsd/crush'):
            d.mkdir(parents=True)
        # The build runs git and go with a fixed environment: the stubs carry their paths.
        for name, text in (('git', GIT), ('go', GO)):
            text = text.replace('"$LOG"', f'"{self.state}/log"').replace('"$STATE/', f'"{self.state}/')
            (bin_ / name).write_text(text)
            (bin_ / name).chmod(0o755)
        assets = self.home / '.local/share/openbsd/crush'
        (assets / 'crush.patch').write_text('patch\n')
        (assets / 'known-good').write_text('v1.0.0\n')
        (assets / 'check.py').write_text(CHECK)
        self.app = self.home / '.local/share/vertrice-crush'
        self.notice = self.home / '.local/state/vertrice/notices/crush'
        self.log = self.state / 'log'
        self.env = dict(os.environ, HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / '.config'),
                        XDG_DATA_HOME=str(self.home / '.local/share'), XDG_CACHE_HOME=str(self.home / '.cache'), PATH=f'{bin_}:/bin:/usr/bin:/usr/local/bin',
                        LOG=str(self.log), STATE=str(self.state))

    def tearDown(self):
        self.scratch.cleanup()

    def setup(self, *args):
        return subprocess.run([sys.executable, str(SETUP), *args], env=self.env, capture_output=True, text=True)

    def selected(self):
        return json.loads((self.app / 'current/installation.json').read_text())

    def test_install_then_up_to_date(self):
        r = self.setup('--tag', 'v1.0.0')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.selected()['tag'], 'v1.0.0')
        self.assertTrue(os.access(self.app / 'current/crush', os.X_OK))
        self.assertTrue((self.app / 'current/LICENSE.md').is_file())
        self.log.unlink()
        r = self.setup('--tag', 'v1.0.0')
        self.assertIn('up to date', r.stdout)
        self.assertFalse(self.log.exists(), 'rebuilt while up to date')

    def test_new_release_keeps_previous_only(self):
        for tag in ('v1.0.0', 'v1.1.0', 'v1.2.0'):
            self.assertEqual(self.setup('--tag', tag).returncode, 0)
        gens = {json.loads((g / 'installation.json').read_text())['tag'] for g in (self.app / 'generations').iterdir()}
        self.assertEqual(gens, {'v1.1.0', 'v1.2.0'})
        self.assertEqual(self.selected()['tag'], 'v1.2.0')

    def test_a_new_patch_rebuilds(self):
        self.setup('--tag', 'v1.0.0')
        (self.home / '.local/share/openbsd/crush/crush.patch').write_text('patch 2\n')
        self.assertIn('installed', self.setup('--tag', 'v1.0.0').stdout)

    def test_failures_keep_current_and_say_why(self):
        self.setup('--tag', 'v1.0.0')
        for fail, why in (('fail-apply', 'the patch does not apply'), ('fail-test', "the patch's tests fail"),
                          ('fail-check', 'fails its check')):
            (self.state / fail).touch()
            r = self.setup('--tag', 'v2.0.0')
            self.assertEqual(r.returncode, 1)
            self.assertEqual(self.selected()['tag'], 'v1.0.0')
            self.assertIn(why, self.notice.read_text())
            self.assertIn('staying on v1.0.0', self.notice.read_text())
            (self.state / fail).unlink()
        self.assertFalse(list(self.app.glob('setup-*')), 'work left behind')
        self.assertEqual(self.setup('--tag', 'v2.0.0').returncode, 0)
        self.assertFalse(self.notice.exists(), 'notice kept after success')

    def test_first_install_falls_back_to_known_good(self):
        os.environ.update(HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / '.config'), XDG_DATA_HOME=str(self.home / '.local/share'), PATH=self.env['PATH'], LOG=str(self.log), STATE=str(self.state))
        module = runpy.run_path(str(SETUP))
        module['main'].__globals__['releases'] = lambda: [
            {'tag_name': 'v9.0.0', 'published_at': '2000-01-01T00:00:00Z', 'draft': False, 'prerelease': False}]
        applies = []
        real_run = subprocess.run
        def run(args, **kw):  # the patch applies to the known-good release only
            args = list(args)
            if args[:1] == ['git'] and 'clone' in args:
                applies.append(args[args.index('--branch') + 1])
            if args[:1] == ['git'] and 'apply' in args and applies[-1] == 'v9.0.0':
                raise subprocess.CalledProcessError(1, args)
            return real_run(args, **kw)
        module['main'].__globals__['subprocess'].run = run
        try:
            self.assertEqual(module['main']([]), 0)
        finally:
            module['main'].__globals__['subprocess'].run = real_run
        self.assertEqual(applies, ['v9.0.0', 'v1.0.0'])
        self.assertEqual(self.selected()['tag'], 'v1.0.0')

    def test_release_age(self):
        newest = runpy.run_path(str(SETUP))['newest_release']
        now = datetime.datetime(2026, 11, 29, tzinfo=datetime.timezone.utc)
        listed = [{'tag_name': t, 'published_at': d, 'draft': False, 'prerelease': p} for t, d, p in (
            ('nightly', '2026-11-29T00:00:00Z', True), ('v0.104.0', '2026-11-27T00:00:00Z', False),
            ('v0.102.0', '2026-11-19T00:00:00Z', False))]
        self.assertEqual(newest(now, listed), 'v0.102.0')
        self.assertIsNone(newest(now, listed[:2]))


if __name__ == '__main__':
    unittest.main()
