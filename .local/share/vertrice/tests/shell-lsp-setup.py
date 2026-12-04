#!/usr/bin/env python3
"""vertrice-shell-lsp-setup with stub git and go: what it selects, keeps and
reports. Nothing is fetched or built."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[4]
SETUP = REPO / '.local/bin/openbsd/vertrice-shell-lsp-setup'
CHECK = REPO / '.local/bin/shell-check'
PIN = '5a417fc0c43b3769e5d876666e5fa2fe7595f9e3'

GIT = r'''#!/bin/sh
echo "git $*" >>"$LOG"
case $1 in
-c) shift 2; for d; do :; done; mkdir -p "$d/third_party/mvdan-sh"
	echo MIT >"$d/LICENSE"; echo BSD >"$d/third_party/mvdan-sh/LICENSE" ;;
-C) case $3 in
	rev-parse) if [ -e "$STATE/moved-tag" ]; then echo 0123456789012345678901234567890123456789; else echo PIN; fi ;;
	apply) [ ! -e "$STATE/fail-apply" ] ;;
	esac ;;
esac
'''.replace('PIN', PIN)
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
        self.app = self.home / '.local/share/vertrice-shell-lsp'
        self.notice = self.home / '.local/state/vertrice/notices/shell-lsp'
        self.log = self.state / 'log'
        self.env = dict(os.environ, HOME=str(self.home), XDG_STATE_HOME=str(self.home / '.local/state'),
                        PATH=f'{bin_}:/bin:/usr/bin:/usr/local/bin')

    def tearDown(self):
        self.scratch.cleanup()

    def setup(self, *args):
        return subprocess.run([sys.executable, str(SETUP), *args], env=self.env, capture_output=True, text=True)

    def selected(self):
        return json.loads((self.app / 'current/installation.json').read_text())

    def test_install_then_up_to_date(self):
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.selected()['commit'], PIN)
        for name in ('shell-lsp-oksh', 'LICENSE', 'mvdan-sh-LICENSE'):
            self.assertTrue((self.app / 'current' / name).is_file(), name)
        log = self.log.read_text()
        self.assertIn('--depth 1 --branch v0.5.27', log)
        self.assertIn('go test auto https://proxy.golang.org sum.golang.org', log)
        self.log.unlink()
        r = self.setup()
        self.assertIn('up to date', r.stdout)
        self.assertFalse(self.log.exists(), 'rebuilt while up to date')

    def test_shell_check_finds_current(self):
        self.setup()
        bad = self.home / 'bad.ksh'
        bad.write_text('#!/bin/ksh\ntypeset -A values\n')
        r = subprocess.run([str(CHECK), str(bad)], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn('SL2101', r.stdout)

    def test_a_new_patch_rebuilds_and_keeps_previous_only(self):
        for text in ('patch 1\n', 'patch 2\n', 'patch 3\n'):
            self.patch.write_text(text)
            r = self.setup()
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('installed', r.stdout)
        self.assertEqual(len(list((self.app / 'generations').iterdir())), 2)
        self.assertNotIn(str(self.app), os.readlink(self.app / 'current'), 'current is not relative')

    def test_failures_keep_current_and_say_why(self):
        self.setup()
        before = os.readlink(self.app / 'current')
        for fail, why in (('moved-tag', 'not the pinned'), ('fail-apply', 'the patch does not apply'),
                          ('fail-test', 'the patched tests fail'), ('fail-check', 'fails its check')):
            self.patch.write_text(f'patch for {fail}\n')
            (self.state / fail).touch()
            r = self.setup()
            self.assertEqual(r.returncode, 1, fail)
            self.assertEqual(os.readlink(self.app / 'current'), before)
            self.assertIn(why, self.notice.read_text())
            self.assertIn('staying on v0.5.27', self.notice.read_text())
            (self.state / fail).unlink()
        self.assertFalse(list(self.app.glob('setup-*')), 'work left behind')
        self.assertEqual(self.setup().returncode, 0)
        self.assertFalse(self.notice.exists(), 'notice kept after success')

    def test_first_install_failure(self):
        (self.state / 'fail-test').touch()
        self.assertEqual(self.setup().returncode, 1)
        self.assertFalse((self.app / 'current').exists())
        self.assertIn('not installed', self.notice.read_text())

    def test_arguments(self):
        r = self.setup('--tag', 'v1')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('usage', r.stderr)


if __name__ == '__main__':
    unittest.main()
