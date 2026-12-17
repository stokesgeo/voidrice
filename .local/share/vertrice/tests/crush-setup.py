#!/usr/bin/env python3
"""vertrice-crush-setup with stub git, go, check.py and Pi: what it selects,
keeps, repairs and reports. Nothing is fetched or built, and no model runs."""
import datetime
import json
import os
from pathlib import Path
import hashlib
import runpy
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[4]
SETUP = REPO / '.local/bin/openbsd/vertrice-crush-setup'

GIT = r'''#!/bin/sh
echo "git $*" >>"$LOG"
case $1 in
clone) for d; do :; done; mkdir -p "$d/third_party/vimbubble"
	echo FSL >"$d/LICENSE.md"; echo MIT >"$d/third_party/vimbubble/LICENSE" ;;
-C) shift 2; while [ "$1" = -c ]; do shift 2; done
	case $1 in
	rev-parse) echo 0123456789012345678901234567890123456789 ;;
	# -p1 --reject is the repair's partial apply; a repaired patch applies.
	apply) [ "$2" = -p1 ] || [ ! -e "$STATE/fail-apply" ] || grep -q repaired "$2" ;;
	diff) cat "$STATE/pi-patch" 2>/dev/null; : ;;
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
# Pi: records its brief and where it ran, "repairs" by leaving pi-patch for
# git diff, and gives its account; pi-fails makes it fail.
PI = r'''#!/bin/sh
for a; do :; done; printf '%s' "$a" >"$STATE/pi-brief"; pwd >"$STATE/pi-cwd"
printf '%s\n' "$@" | head -n 8 >"$STATE/pi-args"
[ -e "$STATE/pi-fails" ] && { printf 'no model\n\nSee:\n  docs/models.md\n' >&2; exit 1; }
cp "$STATE/pi-writes" "$STATE/pi-patch" 2>/dev/null
echo 'Carried the moved hunk onto the new file.'
'''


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
        (assets / 'check.py').write_text(CHECK)
        (assets / 'checks.md').write_text((REPO / '.local/share/openbsd/crush/checks.md').read_text())
        self.assets = assets
        self.app = self.home / '.local/share/vertrice-crush'
        self.notice = self.home / '.local/state/vertrice/notices/crush'
        self.repaired = self.home / '.local/state/vertrice/notices/crush-repair'
        self.log = self.state / 'log'
        self.env = dict(os.environ, XDG_STATE_HOME=str(self.home / '.local/state'), HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / '.config'),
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

    def module(self, listed):
        """The setup as a module, with releases() answering listed (or raising it)."""
        os.environ.update(self.env)
        module = runpy.run_path(str(SETUP))

        def releases():
            if isinstance(listed, Exception):
                raise listed
            return listed
        module['main'].__globals__['releases'] = releases
        return module

    def test_unreadable_releases_keep_current_quietly(self):
        main = self.module(OSError('offline'))['main']
        self.assertEqual(main([]), 1, 'nothing installed and nothing to install')
        self.assertIn('cannot read releases', self.notice.read_text())
        self.assertIn('not installed', self.notice.read_text())
        self.notice.unlink()
        self.assertEqual(self.setup('--tag', 'v1.0.0').returncode, 0)
        self.assertEqual(main([]), 0)
        self.assertFalse(self.notice.exists(), 'a passing network fault is not a warning')
        self.assertEqual(self.selected()['tag'], 'v1.0.0')

    def test_never_an_older_release(self):
        main = self.module([{'tag_name': 'v9.0.0', 'published_at': '2000-01-01T00:00:00Z',
                             'draft': False, 'prerelease': False}])['main']
        (self.state / 'fail-apply').touch()
        self.assertEqual(main([]), 1)
        clones = [line for line in self.log.read_text().splitlines() if line.startswith('git clone')]
        self.assertTrue(clones and all('--branch v9.0.0 ' in c for c in clones), clones)
        self.assertIn('no Pi to repair', self.notice.read_text())

    def pi(self, writes=None):
        stub = self.home / '.local/bin/openbsd/pi'
        stub.parent.mkdir(parents=True, exist_ok=True)
        stub.write_text(PI.replace('"$STATE/', f'"{self.state}/'))
        stub.chmod(0o755)
        # The viceroy: records what it was asked; answers viceroy-says, else install.
        vic = self.home / '.local/bin/vertrice-viceroy'
        vic.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" >"{self.state}/viceroy-asked"\n'
                       f'cat "{self.state}/viceroy-says" 2>/dev/null || echo install\n')
        vic.chmod(0o755)
        if writes is not None:
            (self.state / 'pi-writes').write_text(writes)

    def leftovers(self):
        return list(self.app.glob('repair-*')) + list(self.app.glob('setup-*'))

    def test_pi_repairs_a_broken_patch(self):
        self.setup('--tag', 'v1.0.0')
        (self.assets / 'crush.patch').write_text('patch\n+func TestKept(t *testing.T) {\n')
        self.pi('repaired\n+func TestKept(t *testing.T) {\n')
        (self.state / 'fail-apply').touch()
        r = self.setup('--tag', 'v2.0.0')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.selected()['tag'], 'v2.0.0')
        new = (self.assets / 'crush.patch').read_text()
        self.assertTrue(new.startswith('repaired'), 'the repaired patch replaces crush.patch')
        self.assertEqual(self.selected()['patch_sha256'], hashlib.sha256(new.encode()).hexdigest())
        brief = (self.state / 'pi-brief').read_text()
        self.assertIn('v2.0.0', brief)
        self.assertIn('the patch does not apply', brief)
        self.assertTrue((self.state / 'pi-cwd').read_text().strip().endswith('/src'), 'Pi works in the clone')
        self.assertFalse(self.notice.exists())
        line = self.repaired.read_text()
        self.assertIn('Pi repaired the patch', line)
        report = Path(line.split('read ')[1].split(',')[0]).read_text()
        self.assertIn('Carried the moved hunk', report)
        self.assertIn('+repaired', report)
        self.assertFalse(self.leftovers(), 'work left behind')
        # A later run is up to date with the repaired patch; the notice stays for the owner.
        self.assertIn('up to date', self.setup('--tag', 'v2.0.0').stdout)
        self.assertTrue(self.repaired.exists())

    def test_a_repair_uses_the_model_the_owner_names(self):
        self.setup('--tag', 'v1.0.0')
        self.pi('repaired\n')
        (self.state / 'fail-apply').touch()
        self.setup('--tag', 'v2.0.0')
        self.assertIn('--model\nopenai/gpt-6-luna\n', (self.state / 'pi-args').read_text(), 'Luna without a choice')
        choice = self.home / '.config/vertrice/repair-model'
        choice.parent.mkdir(parents=True)
        choice.write_text('anthropic/claude-opus-5-5\n')
        (self.assets / 'crush.patch').write_text('patch\n')  # broken again on the next release
        self.setup('--tag', 'v3.0.0')
        self.assertIn('--model\nanthropic/claude-opus-5-5\n', (self.state / 'pi-args').read_text())
        line = self.repaired.read_text()
        report = Path(line.split('read ')[1].split(',')[0]).read_text()
        self.assertIn('**Model:** anthropic/claude-opus-5-5', report)

    def test_a_repair_that_drops_a_test_is_refused(self):
        self.setup('--tag', 'v1.0.0')
        old = 'patch\n+func TestKept(t *testing.T) {\n'
        (self.assets / 'crush.patch').write_text(old)
        self.pi('repaired\n')
        (self.state / 'fail-apply').touch()
        r = self.setup('--tag', 'v2.0.0')
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.selected()['tag'], 'v1.0.0')
        self.assertEqual((self.assets / 'crush.patch').read_text(), old)
        self.assertIn('drops tests: TestKept', self.notice.read_text())
        self.assertIn('staying on v1.0.0', self.notice.read_text())
        self.assertIn('could not repair', self.repaired.read_text())

    def test_failed_repairs_keep_current(self):
        self.setup('--tag', 'v1.0.0')
        self.pi()
        (self.state / 'fail-test').touch()
        (self.state / 'pi-fails').touch()
        self.assertEqual(self.setup('--tag', 'v2.0.0').returncode, 1)
        self.assertIn('Pi could not run the repair with openai/gpt-6-luna (no model)', self.notice.read_text())
        self.assertIn("the patch's tests fail", (self.state / 'pi-brief').read_text())
        (self.state / 'pi-fails').unlink()
        self.setup('--tag', 'v2.0.0')  # Pi changes nothing
        self.assertIn('Pi left no patch', self.notice.read_text())
        (self.state / 'pi-writes').write_text('repaired\n')
        (self.state / 'fail-test').unlink()
        (self.state / 'fail-check').touch()  # the repaired build gets further, then fails its check
        self.assertEqual(self.setup('--tag', 'v2.0.0').returncode, 1)
        self.assertIn('repair failed', self.notice.read_text())
        self.assertIn('fails its check', self.notice.read_text())
        self.assertEqual(self.selected()['tag'], 'v1.0.0')
        self.assertEqual((self.assets / 'crush.patch').read_text(), 'patch\n')
        self.assertFalse(self.leftovers(), 'work left behind')

    def test_patch_option_takes_a_relative_path(self):
        (self.home / 'candidate.patch').write_text('candidate\n')
        r = subprocess.run([sys.executable, str(SETUP), '--tag', 'v1.0.0', '--patch', 'candidate.patch'],
                           env=self.env, cwd=self.home, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        applied = [l for l in self.log.read_text().splitlines() if ' apply ' in l]
        self.assertTrue(applied and applied[0].endswith(f' apply {self.home}/candidate.patch'), applied)
        self.assertEqual(self.selected()['patch_sha256'], hashlib.sha256(b'candidate\n').hexdigest())

    def rollback(self):
        return subprocess.run([sys.executable, str(SETUP.parent / 'vertrice-rollback'), 'crush'], env=self.env,
                              capture_output=True, text=True)

    def test_rollback_skips_that_release_until_a_newer_one(self):
        r = self.rollback()
        self.assertEqual(r.returncode, 1)
        self.assertIn('not installed', r.stderr)
        self.setup('--tag', 'v1.0.0')
        r = self.rollback()
        self.assertEqual(r.returncode, 1)
        self.assertIn('no generation before v1.0.0 is kept', r.stderr)
        self.setup('--tag', 'v1.1.0')
        r = self.rollback()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('back on v1.0.0, from v1.1.0', r.stdout)
        self.assertIn('may not read in v1.0.0', r.stdout)
        self.assertEqual(self.selected()['tag'], 'v1.0.0')
        run = subprocess.run([str(self.app / 'current/crush')], capture_output=True, text=True)
        self.assertEqual(run.stdout, 'crush\n', 'the previous generation runs')
        r = self.rollback()
        self.assertEqual(r.returncode, 1, 'the generation kept is the skipped one')
        self.assertIn('no generation before v1.0.0 is kept', r.stderr)
        release = lambda tag: {'tag_name': tag, 'published_at': '2000-01-01T00:00:00Z', 'draft': False, 'prerelease': False}
        self.log.unlink()
        self.assertEqual(self.module([release('v1.1.0'), release('v1.0.0')])['main']([]), 0)
        self.assertEqual(self.selected()['tag'], 'v1.0.0', 'the skipped release came back')
        self.assertFalse(self.log.exists(), 'built the skipped release')
        self.assertEqual(self.module([release('v1.2.0'), release('v1.1.0')])['main']([]), 0)
        self.assertEqual(self.selected()['tag'], 'v1.2.0', 'a newer release is taken')
        kept = {json.loads((g / 'installation.json').read_text())['tag'] for g in (self.app / 'generations').iterdir()}
        self.assertEqual(kept, {'v1.0.0', 'v1.2.0'}, 'the rolled-back generation, current before this one, is kept')
        self.assertFalse((self.app / 'skip').exists(), 'the skip ends with a newer release')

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
