#!/usr/bin/env python3
"""vertrice-lsp-setup with stub git, go and Pi: what it selects, keeps,
repairs and reports. Nothing is fetched or built, and no model runs."""
import datetime
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[4]
SETUP = REPO / '.local/bin/openbsd/vertrice-lsp-setup'
CHECK = REPO / '.local/bin/shell-check'

GIT = r'''#!/bin/sh
echo "git $*" >>"$LOG"
case $1 in
-c) shift 2; for d; do :; done; mkdir -p "$d/third_party/mvdan-sh"
	echo MIT >"$d/LICENSE"; echo BSD >"$d/third_party/mvdan-sh/LICENSE" ;;
-C) shift 2; while [ "$1" = -c ]; do shift 2; done
	case $1 in
	rev-parse) echo 0123456789012345678901234567890123456789 ;;
	# -p1 --reject is the repair's partial apply; a repaired patch applies.
	apply) [ "$2" = -p1 ] || [ ! -e "$STATE/fail-apply" ] || grep -q repaired "$2" ;;
	diff) cat "$STATE/pi-patch" 2>/dev/null; : ;;
	esac ;;
esac
'''
# The built stub lints like the real one: ksh93's typeset -A is SL2101.
GO = r'''#!/bin/sh
echo "go $1 $GOTOOLCHAIN $GOPROXY $GOSUMDB" >>"$LOG"
case $1 in
test) mkdir -p "$HOME/modules/m"; chmod 555 "$HOME/modules/m" "$HOME/modules"  # as Go leaves its cache
	[ ! -e "$STATE/fail-test" ] ;;
build) while [ "$1" != -o ]; do shift; done
	cat >"$2" <<'EOF'
#!/bin/sh
for f; do :; done
[ -e "$STATE/fail-check" ] && exit 0
grep -q 'typeset -A' "$f" && { echo "$f:2:1: SL2101"; exit 1; }
exit 0
EOF
	chmod +x "$2" ;;
esac
'''
# Pi: records its brief, "repairs" by leaving pi-patch for git diff, gives its account.
PI = r'''#!/bin/sh
for a; do :; done; printf '%s' "$a" >"$STATE/pi-brief"
cp "$STATE/pi-writes" "$STATE/pi-patch" 2>/dev/null
echo 'Carried the dialect hunk onto the new parser.'
'''


class Setup(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix='shell-lsp-setup-test-')
        self.home = Path(self.scratch.name)
        self.state = self.home / 'state'
        bin_ = self.home / 'bin'
        assets = self.home / '.local/share/vertrice/shell-lsp-oksh'
        for d in (self.state, bin_, assets):
            d.mkdir(parents=True)
        # The build runs git and go with a fixed environment: the stubs carry their paths.
        for name, text in (('git', GIT), ('go', GO)):
            text = text.replace('"$LOG"', f'"{self.state}/log"').replace('"$STATE/', f'"{self.state}/')
            (bin_ / name).write_text(text)
            (bin_ / name).chmod(0o755)
        self.patch = assets / 'shell-lsp-oksh.patch'
        self.patch.write_text('patch\n')
        (assets / 'checks.md').write_text((REPO / '.local/share/vertrice/shell-lsp-oksh/checks.md').read_text())
        self.app = self.home / '.local/share/vertrice-shell-lsp'
        self.notice = self.home / '.local/state/vertrice/notices/shell-lsp'
        self.repaired = self.home / '.local/state/vertrice/notices/shell-lsp-repair'
        self.log = self.state / 'log'
        self.env = dict(os.environ, HOME=str(self.home), XDG_STATE_HOME=str(self.home / '.local/state'),
                        XDG_CONFIG_HOME=str(self.home / '.config'), PATH=f'{bin_}:/bin:/usr/bin:/usr/local/bin')

    def tearDown(self):
        self.scratch.cleanup()

    def setup(self, *args):
        return subprocess.run([sys.executable, str(SETUP), *args], env=self.env, capture_output=True, text=True)

    def selected(self):
        return json.loads((self.app / 'current/installation.json').read_text())

    def pi(self, writes):
        stub = self.home / '.local/bin/openbsd/pi'
        stub.parent.mkdir(parents=True, exist_ok=True)
        stub.write_text(PI.replace('"$STATE/', f'"{self.state}/'))
        stub.chmod(0o755)
        # The viceroy: records what it was asked; answers viceroy-says, else install.
        vic = self.home / '.local/bin/vertrice-viceroy'
        vic.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" >"{self.state}/viceroy-asked"\n'
                       f'cat "{self.state}/viceroy-says" 2>/dev/null || echo install\n')
        vic.chmod(0o755)
        (self.state / 'pi-writes').write_text(writes)

    def test_install_then_up_to_date(self):
        r = self.setup('--tag', 'v0.5.27')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.selected()['tag'], 'v0.5.27')
        for name in ('shell-lsp-oksh', 'LICENSE', 'mvdan-sh-LICENSE'):
            self.assertTrue((self.app / 'current' / name).is_file(), name)
        log = self.log.read_text()
        self.assertIn('--depth 1 --branch v0.5.27', log)
        self.assertIn('go test auto https://proxy.golang.org sum.golang.org', log)
        self.log.unlink()
        r = self.setup('--tag', 'v0.5.27')
        self.assertIn('up to date', r.stdout)
        self.assertFalse(self.log.exists(), 'rebuilt while up to date')

    def test_shell_check_finds_current(self):
        self.setup('--tag', 'v0.5.27')
        bad = self.home / 'bad.ksh'
        bad.write_text('#!/bin/ksh\ntypeset -A values\n')
        r = subprocess.run([str(CHECK), str(bad)], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn('SL2101', r.stdout)

    def test_a_new_release_or_patch_rebuilds_and_keeps_previous_only(self):
        for tag, text in (('v0.5.27', 'patch 1\n'), ('v0.5.27', 'patch 2\n'), ('v0.5.28', 'patch 2\n')):
            self.patch.write_text(text)
            r = self.setup('--tag', tag)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('installed', r.stdout)
        self.assertEqual(self.selected()['tag'], 'v0.5.28')
        self.assertEqual(len(list((self.app / 'generations').iterdir())), 2)
        self.assertNotIn(str(self.app), os.readlink(self.app / 'current'), 'current is not relative')

    def test_failures_keep_current_and_say_why(self):
        self.setup('--tag', 'v0.5.27')
        before = os.readlink(self.app / 'current')
        for fail, why in (('fail-apply', 'the patch does not apply'), ('fail-test', 'the patched tests fail'),
                          ('fail-check', 'fails its check')):
            (self.state / fail).touch()
            r = self.setup('--tag', 'v0.5.28')
            self.assertEqual(r.returncode, 1, fail)
            self.assertEqual(os.readlink(self.app / 'current'), before)
            self.assertIn(why, self.notice.read_text())
            self.assertIn('no Pi to repair', self.notice.read_text())
            self.assertIn('staying on v0.5.27', self.notice.read_text())
            (self.state / fail).unlink()
        self.assertFalse(list(self.app.glob('setup-*')) + list(self.app.glob('repair-*')), 'work left behind')
        self.assertEqual(self.setup('--tag', 'v0.5.28').returncode, 0)
        self.assertFalse(self.notice.exists(), 'notice kept after success')

    def test_first_install_failure(self):
        (self.state / 'fail-test').touch()
        self.assertEqual(self.setup('--tag', 'v0.5.27').returncode, 1)
        self.assertFalse((self.app / 'current').exists())
        self.assertIn('not installed', self.notice.read_text())

    def test_pi_repairs_a_broken_patch(self):
        self.setup('--tag', 'v0.5.27')
        self.patch.write_text('patch\n+func TestOksh(t *testing.T) {\n')
        self.pi('repaired\n+func TestOksh(t *testing.T) {\n')
        (self.state / 'fail-apply').touch()
        r = self.setup('--tag', 'v0.5.28')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.selected()['tag'], 'v0.5.28')
        self.assertTrue(self.patch.read_text().startswith('repaired'))
        brief = (self.state / 'pi-brief').read_text()
        self.assertIn('shell-lsp v0.5.28', brief)
        self.assertIn('the patch does not apply', brief)
        self.assertIn('SL2101', brief, 'checks.md reaches Pi')
        self.assertIn('Pi repaired the patch', self.repaired.read_text())
        self.assertFalse(self.notice.exists())
        self.assertFalse(list(self.app.glob('setup-*')) + list(self.app.glob('repair-*')), 'work left behind')

    def test_a_repair_that_drops_a_test_is_refused(self):
        self.setup('--tag', 'v0.5.27')
        self.patch.write_text('patch\n+func TestOksh(t *testing.T) {\n')
        self.pi('repaired\n')
        (self.state / 'fail-apply').touch()
        self.assertEqual(self.setup('--tag', 'v0.5.28').returncode, 1)
        self.assertEqual(self.selected()['tag'], 'v0.5.27')
        self.assertIn('drops tests: TestOksh', self.notice.read_text())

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

    def test_follows_the_newest_release_a_week_old(self):
        main = self.module([{'tag_name': 'v0.5.30', 'published_at': '2099-01-01T00:00:00Z', 'draft': False, 'prerelease': False},
                            {'tag_name': 'v0.5.29', 'published_at': '2000-01-01T00:00:00Z', 'draft': False, 'prerelease': False}])['main']
        self.assertEqual(main([]), 0)
        self.assertEqual(self.selected()['tag'], 'v0.5.29')

    def test_unreadable_releases_keep_current_quietly(self):
        self.setup('--tag', 'v0.5.27')
        self.assertEqual(self.module(OSError('offline'))['main']([]), 0)
        self.assertEqual(self.selected()['tag'], 'v0.5.27')
        self.assertFalse(self.notice.exists())

    def rollback(self):
        return subprocess.run([sys.executable, str(SETUP.parent / 'vertrice-rollback'), 'lsp'], env=self.env,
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
        bad = self.home / 'bad.ksh'
        bad.write_text('#!/bin/ksh\ntypeset -A values\n')
        run = subprocess.run([str(self.app / 'current/shell-lsp-oksh'), 'check', str(bad)], capture_output=True, text=True)
        self.assertIn('SL2101', run.stdout, 'the previous generation runs')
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
        now = datetime.datetime(2026, 12, 7, tzinfo=datetime.timezone.utc)
        listed = [{'tag_name': t, 'published_at': d, 'draft': False, 'prerelease': False} for t, d in (
            ('v0.5.29', '2026-12-04T06:55:19Z'), ('v0.5.27', '2026-11-22T19:13:30Z'))]
        self.assertEqual(newest(now, listed), 'v0.5.27')
        self.assertIsNone(newest(now, listed[:1]))

    def test_arguments(self):
        r = self.setup('--patch', 'x')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('usage', r.stderr)


if __name__ == '__main__':
    unittest.main()
