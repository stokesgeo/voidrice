#!/usr/bin/env python3
"""vertrice-hermes-setup with stub git, uv, pkg_info, check.py and Hermes: what
it selects, keeps, reports, leaves to OpenBSD's packages and adds to ~/.hermes.
Nothing is fetched."""
import datetime
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

SETUP = Path(__file__).resolve().parents[4] / '.local/bin/openbsd/vertrice-hermes-setup'

GIT = r'''#!/bin/sh
echo "git $*" >>"@STATE@/log"
case $1 in
clone|-c) for d; do :; done; mkdir -p "$d"
	printf '[[package]]\nname = "cryptography"\nversion = "50.0.2"\n[[package]]\nname = "Pillow"\nversion = "13.0.0"\n[[package]]\nname = "pydantic-core"\nversion = "2.50.1"\n' >"$d/uv.lock" ;;
-C) shift 2; while [ "$1" = -c ]; do shift 2; done
	case $1 in
	rev-parse) echo 0123456789012345678901234567890123456789 ;;
	# -p1 --reject is the repair's partial apply; a repaired patch applies.
	apply) [ "$2" = -p1 ] || [ ! -e "@STATE@/fail-apply" ] || grep -q repaired "$2" ;;
	diff) cat "@STATE@/pi-patch" 2>/dev/null; : ;;
	esac ;;
esac
'''
UV = r'''#!/bin/sh
echo "uv $*" >>"@STATE@/log"
case $1 in
venv) for d; do :; done; mkdir -p "$d/bin"; cp "@STATE@/hermes" "$d/bin/hermes" ;;
sync) [ ! -e "@STATE@/fail-sync" ] ;;
esac
'''
PKG_INFO = '#!/bin/sh\nprintf "%s\\n" py3-cryptography-51.0.1 py3-Pillow-13.0.0p0 py3-pydantic-core-2.46.5 py3-cffi-2.1.1\n'
# Hermes's config commands, as the setup uses them; the list lives in $STATE.
HERMES = r'''#!/bin/sh
echo "$*" >>"$STATE/hermes-log"
[ ! -e "$STATE/fail-hermes" ] || { echo 'config is broken' >&2; exit 1; }
case "$1 $2 $3" in
'config get skills.external_dirs') cat "$STATE/external_dirs" 2>/dev/null || echo '[]' ;;
'config set skills.external_dirs') printf '%s\n' "$4" >"$STATE/external_dirs" ;;
'config get plugins.enabled') cat "$STATE/enabled" 2>/dev/null || { echo 'Config key not set: plugins.enabled' >&2; exit 1; } ;;
'config set plugins.enabled') printf '%s\n' "$4" >"$STATE/enabled" ;;
*) exit 2 ;;
esac
'''
CHECK = 'import os, sys\nsys.exit(1 if os.path.exists(os.environ["STATE"] + "/fail-check") else 0)\n'


# Pi: records its brief, "repairs" by leaving pi-patch for git diff, and gives its account.
PI = r'''#!/bin/sh
for a; do :; done; printf '%s' "$a" >"@STATE@/pi-brief"
[ -e "@STATE@/pi-fails" ] && { echo 'no model' >&2; exit 1; }
cp "@STATE@/pi-writes" "@STATE@/pi-patch" 2>/dev/null
echo 'Carried the moved hunk.'
'''


class Setup(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix='hermes-setup-test-')
        self.home = Path(self.scratch.name)
        self.state = self.home / 'state'
        bin_ = self.home / 'bin'
        assets = self.home / '.local/share/openbsd/hermes'
        for d in (self.state, bin_, assets):
            d.mkdir(parents=True)
        for name, text in (('git', GIT), ('uv', UV), ('pkg_info', PKG_INFO)):
            (bin_ / name).write_text(text.replace('@STATE@', str(self.state)))
            (bin_ / name).chmod(0o755)
        (assets / 'hermes.patch').write_text('patch\n')
        (assets / 'check.py').write_text(CHECK)
        (assets / 'checks.md').write_text((SETUP.parents[3] / '.local/share/openbsd/hermes/checks.md').read_text())
        (self.state / 'hermes').write_text(HERMES)
        (self.state / 'hermes').chmod(0o755)
        self.assets = assets
        self.app = self.home / '.local/share/vertrice-hermes'
        self.notice = self.home / '.local/state/vertrice/notices/hermes'
        self.log = self.state / 'log'
        self.env = dict(os.environ, HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / '.config'),
                        XDG_DATA_HOME=str(self.home / '.local/share'), XDG_CACHE_HOME=str(self.home / '.cache'),
                        XDG_STATE_HOME=str(self.home / '.local/state'),
                        PATH=f'{bin_}:/bin:/usr/bin:/usr/local/bin', STATE=str(self.state))

    def tearDown(self):
        self.scratch.cleanup()

    def setup(self, *args):
        return subprocess.run([sys.executable, str(SETUP), *args], env=self.env, capture_output=True, text=True)

    def selected(self):
        return json.loads((self.app / 'current/installation.json').read_text())['tag']

    def test_install_then_up_to_date(self):
        r = self.setup('--tag', 'v1.0.0')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.selected(), 'v1.0.0')
        self.assertTrue(os.access(self.app / 'current/venv/bin/hermes', os.X_OK))
        log = self.log.read_text()
        self.assertIn('--system-site-packages', log)
        self.assertIn('sync -q --frozen --no-dev', log)
        self.log.unlink()
        self.assertIn('up to date', self.setup('--tag', 'v1.0.0').stdout)
        self.assertFalse(self.log.exists())

    def test_packaged_versions_come_from_openbsd(self):
        self.setup('--tag', 'v1.0.0')
        sync = [l for l in self.log.read_text().splitlines() if l.startswith('uv sync')][0]
        self.assertIn('--no-install-package cryptography', sync, 'a newer package was not used')
        self.assertIn('--no-install-package Pillow', sync, 'p0 suffix not ignored')
        self.assertNotIn('pydantic-core', sync, 'an older package was used')

    def test_new_release_keeps_previous_only(self):
        for tag in ('v1.0.0', 'v1.1.0', 'v1.2.0'):
            self.assertEqual(self.setup('--tag', tag).returncode, 0)
        kept = {json.loads((g / 'installation.json').read_text())['tag'] for g in (self.app / 'generations').iterdir()}
        self.assertEqual(kept, {'v1.1.0', 'v1.2.0'})

    def test_failures_keep_current_and_say_why(self):
        self.setup('--tag', 'v1.0.0')
        for fail, why in (('fail-apply', 'the patch does not apply'), ('fail-sync', 'dependencies do not build'),
                          ('fail-check', 'fails its check')):
            (self.state / fail).touch()
            self.assertEqual(self.setup('--tag', 'v2.0.0').returncode, 1)
            self.assertEqual(self.selected(), 'v1.0.0')
            self.assertIn(why, self.notice.read_text())
            self.assertIn('staying on v1.0.0', self.notice.read_text())
            (self.state / fail).unlink()
        self.assertEqual(len(list((self.app / 'generations').iterdir())), 1, 'failed build kept')
        self.assertEqual(self.setup('--tag', 'v2.0.0').returncode, 0)
        self.assertFalse(self.notice.exists())

    def pi(self, writes=None):
        stub = self.home / '.local/bin/openbsd/pi'
        stub.parent.mkdir(parents=True, exist_ok=True)
        stub.write_text(PI.replace('@STATE@', str(self.state)))
        stub.chmod(0o755)
        # The viceroy: records what it was asked; answers viceroy-says, else install.
        vic = self.home / '.local/bin/vertrice-viceroy'
        vic.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" >"{self.state}/viceroy-asked"\n'
                       f'cat "{self.state}/viceroy-says" 2>/dev/null || echo install\n')
        vic.chmod(0o755)
        if writes is not None:
            (self.state / 'pi-writes').write_text(writes)

    def test_pi_repairs_a_patch_that_does_not_apply(self):
        self.setup('--tag', 'v1.0.0')
        self.pi('repaired\n')
        (self.state / 'fail-apply').touch()
        r = self.setup('--tag', 'v2.0.0')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.selected(), 'v2.0.0')
        self.assertEqual((self.assets / 'hermes.patch').read_text(), 'repaired\n')
        self.assertIn('v2.0.0: the patch does not apply', (self.state / 'pi-brief').read_text())
        self.assertIn('py_compile', (self.state / 'pi-brief').read_text())  # Hermes's checks
        line = (self.home / '.local/state/vertrice/notices/hermes-repair').read_text()
        self.assertIn('Pi repaired the patch', line)
        self.assertIn('Carried the moved hunk', Path(line.split('read ')[1].split(',')[0]).read_text())
        self.assertFalse(self.notice.exists())
        self.assertFalse(list(self.app.glob('repair-*')), 'work left behind')
        self.assertIn('up to date', self.setup('--tag', 'v2.0.0').stdout)

    def test_a_failed_repair_keeps_current(self):
        self.setup('--tag', 'v1.0.0')
        self.pi('repaired\n')
        (self.state / 'fail-check').touch()  # Pi's patch builds, and still fails the check
        self.assertEqual(self.setup('--tag', 'v2.0.0').returncode, 1)
        self.assertEqual(self.selected(), 'v1.0.0')
        self.assertEqual((self.assets / 'hermes.patch').read_text(), 'patch\n')
        self.assertIn('fails its check; repair failed', self.notice.read_text())
        self.assertIn('staying on v1.0.0', self.notice.read_text())
        self.assertIn('could not repair', (self.home / '.local/state/vertrice/notices/hermes-repair').read_text())
        # A dependency that will not build is not the patch's fault: no repair.
        (self.state / 'fail-check').unlink()
        (self.state / 'fail-sync').touch()
        (self.state / 'pi-brief').unlink()
        self.assertEqual(self.setup('--tag', 'v2.0.0').returncode, 1)
        self.assertFalse((self.state / 'pi-brief').exists())

    def test_never_an_older_release(self):
        os.environ.update({k: v for k, v in self.env.items() if k in ('HOME', 'PATH', 'STATE', 'XDG_CACHE_HOME', 'XDG_STATE_HOME')})
        g = runpy.run_path(str(SETUP))['main'].__globals__
        g['releases'] = lambda: [{'tag_name': 'v9.0.0', 'published_at': '2000-01-01T00:00:00Z',
                                  'draft': False, 'prerelease': False}]
        tried = []
        def build(tag, gen, patch):
            tried.append(tag)
            raise RuntimeError(f'{tag}: the patch does not apply')
        g['build'] = build
        self.assertIn('not installed', g['setup']([]))
        self.assertEqual(tried, ['v9.0.0'])

    def test_unreadable_releases_keep_current_quietly(self):
        os.environ.update({k: v for k, v in self.env.items() if k in ('HOME', 'PATH', 'STATE', 'XDG_CACHE_HOME', 'XDG_STATE_HOME')})
        g = runpy.run_path(str(SETUP))['main'].__globals__
        def offline():
            raise OSError('offline')
        g['releases'] = offline
        g['installed'] = lambda: {}
        self.assertIn('cannot read releases', g['setup']([]))
        g['installed'] = lambda: {'tag': 'v1.0.0'}
        self.assertIsNone(g['setup']([]))

    def rollback(self):
        return subprocess.run([sys.executable, str(SETUP.parent / 'vertrice-rollback'), 'hermes'], env=self.env,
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
        self.assertEqual(self.selected(), 'v1.0.0')
        run = subprocess.run([str(self.app / 'current/venv/bin/hermes'), 'config', 'get', 'skills.external_dirs'],
                             env=self.env, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, 'the previous generation runs')
        r = self.rollback()
        self.assertEqual(r.returncode, 1, 'the generation kept is the skipped one')
        self.assertIn('no generation before v1.0.0 is kept', r.stderr)
        os.environ.update({k: v for k, v in self.env.items() if k in ('HOME', 'PATH', 'STATE', 'XDG_CACHE_HOME', 'XDG_STATE_HOME')})
        g = runpy.run_path(str(SETUP))['main'].__globals__
        release = lambda tag: {'tag_name': tag, 'published_at': '2000-01-01T00:00:00Z', 'draft': False, 'prerelease': False}
        g['releases'] = lambda: [release('v1.1.0'), release('v1.0.0')]
        self.log.unlink()
        self.assertIsNone(g['setup']([]))
        self.assertEqual(self.selected(), 'v1.0.0', 'the skipped release came back')
        self.assertFalse(self.log.exists(), 'built the skipped release')
        g['releases'] = lambda: [release('v1.2.0'), release('v1.1.0')]
        self.assertIsNone(g['setup']([]))
        self.assertEqual(self.selected(), 'v1.2.0', 'a newer release is taken')
        kept = {json.loads((g / 'installation.json').read_text())['tag'] for g in (self.app / 'generations').iterdir()}
        self.assertEqual(kept, {'v1.0.0', 'v1.2.0'}, 'the rolled-back generation, current before this one, is kept')
        self.assertFalse((self.app / 'skip').exists(), 'the skip ends with a newer release')

    def test_adopts_agents_and_keeps_the_owners_settings(self):
        (self.state / 'external_dirs').write_text('["/owner/skills"]\n')
        self.assertEqual(self.setup('--tag', 'v1.0.0').returncode, 0)
        dirs = json.loads((self.state / 'external_dirs').read_text())
        self.assertEqual(dirs, ['/owner/skills', '~/.agents/skills'])
        link = self.home / '.hermes/plugins/agents-md'
        self.assertEqual(Path(os.readlink(link)), self.assets / 'agents')
        guard = self.home / '.hermes/plugins/vertrice-guard'
        self.assertEqual(Path(os.readlink(guard)), self.assets / 'guard')
        self.assertEqual(json.loads((self.state / 'enabled').read_text()), ['agents-md', 'vertrice-guard'])
        # Up to date: adopted again, nothing doubled; the same folder spelt out counts.
        (self.state / 'external_dirs').write_text(json.dumps(['/owner/skills', str(self.home / '.agents/skills/')]))
        (self.state / 'hermes-log').unlink()
        self.assertEqual(self.setup('--tag', 'v1.0.0').returncode, 0)
        self.assertNotIn('config set', (self.state / 'hermes-log').read_text())
        self.assertEqual(len(json.loads((self.state / 'external_dirs').read_text())), 2)
        self.assertEqual(json.loads((self.state / 'enabled').read_text()), ['agents-md', 'vertrice-guard'])

    def test_owners_plugin_folder_is_left_alone(self):
        own = self.home / '.hermes/plugins/agents-md'
        own.mkdir(parents=True)
        self.assertEqual(self.setup('--tag', 'v1.0.0').returncode, 0)
        self.assertFalse(own.is_symlink())

    def test_hermes_home_moved(self):
        self.env['HERMES_HOME'] = str(self.home / 'elsewhere')
        self.assertEqual(self.setup('--tag', 'v1.0.0').returncode, 0)
        self.assertTrue((self.home / 'elsewhere/plugins/agents-md').is_symlink())
        self.assertTrue((self.home / 'elsewhere/plugins/vertrice-guard').is_symlink())

    def test_adopt_failure_says_why(self):
        self.setup('--tag', 'v1.0.0')
        (self.state / 'fail-hermes').touch()
        self.assertEqual(self.setup('--tag', 'v1.0.0').returncode, 1)
        self.assertIn('does not see ~/.agents (config is broken)', self.notice.read_text())
        (self.state / 'fail-hermes').unlink()
        self.assertEqual(self.setup('--tag', 'v1.0.0').returncode, 0)
        self.assertFalse(self.notice.exists())

    def test_release_choice(self):
        newest = runpy.run_path(str(SETUP))['newest_release']
        now = datetime.datetime(2026, 11, 29, tzinfo=datetime.timezone.utc)
        listed = [{'tag_name': t, 'published_at': d, 'draft': False, 'prerelease': False} for t, d in (
            ('canary.20261129T161541Z-v0.23.5', '2026-11-01T00:00:00Z'), ('v0.23.5', '2026-11-28T03:20:13Z'),
            ('v0.23.4', '2026-11-24T08:17:06Z'), ('v0.23.3', '2026-11-20T00:34:38Z'))]
        self.assertEqual(newest(now, listed), 'v0.23.3')


if __name__ == '__main__':
    unittest.main()
