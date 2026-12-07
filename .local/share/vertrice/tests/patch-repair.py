#!/usr/bin/env python3
"""vertrice-patch-repair with real git and patch and a stand-in Pi: an unpacked
release becomes a repository, a -p0 patch keeps its form and its explanation,
and the candidate is proved before it replaces the patch. No model runs."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

REPAIR = Path(__file__).resolve().parents[4] / '.local/bin/openbsd/vertrice-patch-repair'

# Pi: runs $STATE/pi-does in the copy it was given, and gives its account.
PI = '#!/bin/sh\ncd "$PWD" && sh "$STATE/pi-does" && echo "Carried the hunk onto the moved code."\n'
# The setup's proof: the candidate (its last argument) must apply -p0 to the
# new release and give the wanted file.
VERIFY = r'''#!/bin/sh
for c; do :; done; echo "$c" >"$STATE/candidate"
rm -rf "$STATE/proof"; cp -R "$STATE/release" "$STATE/proof"
cd "$STATE/proof" && patch -p0 -s -f -i "$c" >/dev/null && cmp -s b.c "$STATE/wanted"
'''
OLD = '''Node for OpenBSD (patch -p0): why each hunk is here.

--- a.c.orig
+++ a.c
@@ -1,2 +1,2 @@
 int a;
-int x = 1;
+int x = 2;
--- b.c.orig
+++ b.c
@@ -1,2 +1,2 @@
 int b;
-int y = 1;
+int y = 2;
'''


class Repair(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='patch-repair-test-')
        self.home = Path(self.tmp.name)
        self.state = self.home / 'state'
        bin_ = self.home / '.local/bin/openbsd'
        for d in (self.state, bin_, self.home / 'assets'):
            d.mkdir(parents=True)
        (bin_ / 'pi').write_text(PI)
        (bin_ / 'pi').chmod(0o755)
        # The viceroy: records what it was asked; answers viceroy-says, else install.
        vic = self.home / '.local/bin/vertrice-viceroy'
        vic.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" >"{self.state}/viceroy-asked"\n'
                       f'cat "{self.state}/viceroy-says" 2>/dev/null || echo install\n')
        vic.chmod(0o755)
        (self.home / 'verify').write_text(VERIFY)
        # The new release: upstream changed y's type in b.c, so the b.c hunk is rejected.
        release = self.state / 'release'
        release.mkdir()
        (release / 'a.c').write_text('int a;\nint x = 1;\n')
        (release / 'b.c').write_text('int b;\nlong y = 1;\n')
        (release / 'config.h.orig').write_text('upstream ships this\n')  # not a leftover
        (self.state / 'wanted').write_text('int b;\nlong y = 2;\n')
        self.patch = self.home / 'assets/node.patch'
        self.patch.write_text(OLD)
        (self.home / 'failure.json').write_text('{"message": "node.patch does not apply", "step": "apply"}')
        (self.home / 'checks.md').write_text('## Checks\n')
        self.env = dict(os.environ, HOME=str(self.home), STATE=str(self.state),
                        XDG_STATE_HOME=str(self.home / '.local/state'), XDG_CONFIG_HOME=str(self.home / '.config'))

    def tearDown(self):
        self.tmp.cleanup()

    def repair(self, does):
        (self.state / 'pi-does').write_text(does)
        work = self.home / 'work'
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir()
        src = work / 'src'
        shutil.copytree(self.state / 'release', src)  # unpacked, not a repository
        return subprocess.run([sys.executable, str(REPAIR), '-p', '0', 'node', 'v9', str(src), str(self.patch),
                               str(self.home / 'failure.json'), str(self.home / 'checks.md'), '--',
                               'sh', str(self.home / 'verify')],
                              env=self.env, capture_output=True, text=True)

    def test_a_p0_patch_is_repaired_in_its_own_form(self):
        r = self.repair('test -e b.c.rej && sed "s/y = 1/y = 2/" b.c >b.new && mv b.new b.c\n')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(Path((self.state / 'candidate').read_text().strip()).name, 'node.patch')
        new = self.patch.read_text()
        self.assertTrue(new.startswith('Node for OpenBSD (patch -p0): why each hunk is here.\n\n'), new)
        self.assertIn('--- a.c\n+++ a.c\n', new)
        self.assertIn('--- b.c\n+++ b.c\n', new)
        self.assertNotIn('b/b.c', new)
        self.assertNotIn('.rej', new)
        self.assertNotIn('config.h.orig', new, "upstream's own .orig is not removed")
        report = (self.home / '.local/state/vertrice/reports/node-v9.md').read_text()
        self.assertIn('**Model:** openai/gpt-6-luna', report)
        asked = (self.state / 'viceroy-asked').read_text()
        self.assertIn('Install the repaired patch?', asked)
        self.assertTrue(asked.endswith('install\nreject\n'), asked)
        page = Path(asked.split('? ', 1)[1].split(' has what failed')[0]).read_text()
        self.assertIn("## Pi's account\n\nCarried the hunk", page)
        self.assertIn('+long y = 2;', page)
        self.assertIn('Carried the hunk', report)
        self.assertIn('Pi repaired the patch', (self.home / '.local/state/vertrice/notices/node-repair').read_text())

    def test_a_candidate_that_fails_its_proof_leaves_the_patch(self):
        r = self.repair('sed "s/y = 1/y = 3/" b.c >b.new && mv b.new b.c\n')
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.patch.read_text(), OLD)
        self.assertIn('the repaired build failed', r.stderr)
        self.assertIn('could not repair', (self.home / '.local/state/vertrice/notices/node-repair').read_text())

    def test_pi_brings_the_explanation_up_to_date(self):
        r = self.repair('sed "s/y = 1/y = 2/" b.c >b.new && mv b.new b.c\n'
                        'test -s ../explanation.txt && echo "Node for OpenBSD (patch -p0): y is long now." >../explanation.txt\n')
        self.assertEqual(r.returncode, 0, r.stderr)
        new = self.patch.read_text()
        self.assertTrue(new.startswith('Node for OpenBSD (patch -p0): y is long now.\n\ndiff --git'), new)
        self.assertNotIn('why each hunk', new)

    def test_the_viceroy_can_stop_a_repair(self):
        does = 'sed "s/y = 1/y = 2/" b.c >b.new && mv b.new b.c\n'
        for says, why in (('reject\nDecided by: it drops the IBT hunk', 'the viceroy rejected the repair: reject'),
                          ('OWNER: keep the -z nobtcfi hunk?\nTrade-off: x', 'the viceroy left the repair to you: keep')):
            (self.state / 'viceroy-says').write_text(says + '\n')
            (self.state / 'candidate').unlink(missing_ok=True)
            r = self.repair(does)
            self.assertEqual(r.returncode, 1)
            self.assertIn(why, r.stderr)
            self.assertEqual(self.patch.read_text(), OLD)
            self.assertFalse((self.state / 'candidate').exists(), 'built after the viceroy said no')
            report = (self.home / '.local/state/vertrice/reports/node-v9.md').read_text()
            self.assertIn('## The viceroy', report)

    def test_no_change_is_no_patch(self):
        r = self.repair('git checkout -q -- .\n')  # undoes even what applied
        self.assertEqual(r.returncode, 1)
        self.assertIn('Pi left no patch', r.stderr)
        self.assertEqual(self.patch.read_text(), OLD)


if __name__ == '__main__':
    if not shutil.which('git') or not shutil.which('patch'):
        print('patch-repair: no git or patch; skipped')
        sys.exit(0)
    unittest.main()
