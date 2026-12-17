#!/usr/bin/env python3
"""vertrice-pi-setup with stub npm and check.py: what it selects, keeps
and reports. Nothing is fetched."""
import datetime
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

SETUP = Path(__file__).resolve().parents[4] / '.local/bin/openbsd/vertrice-pi-setup'
SETTINGS = Path(__file__).resolve().parents[4] / '.local/share/openbsd/pi/settings.json'
ROLLBACK = SETUP.parent / 'vertrice-rollback'

NPM = r'''#!/bin/sh
echo "npm $*" >>"$STATE/log"
while [ "$1" != install ] && [ "$1" != audit ] && [ "$1" != rebuild ]; do
	[ "$1" = --prefix ] && prefix=$2
	shift
done
case $1 in
install) [ ! -e "$STATE/fail-install" ] || exit 1
	mkdir -p "$prefix/node_modules/.bin"; printf '#!/bin/sh\necho pi\n' >"$prefix/node_modules/.bin/pi"
	chmod +x "$prefix/node_modules/.bin/pi" ;;
audit) [ ! -e "$STATE/fail-signatures" ] ;;
rebuild) echo "rebuild env: $npm_config_nodedir $MAKE" >>"$STATE/log"; [ ! -e "$STATE/fail-native" ] ;;
esac
'''
CHECK = ('import os, sys\nopen(os.environ["STATE"] + "/check", "w").write(" ".join(sys.argv[1:]))\n'
         'sys.exit(1 if os.path.exists(os.environ["STATE"] + "/fail-check") else 0)\n')
PACKAGES = 'pi-agent-board@0.2.5\tsettings\tnode-pty\npi-messenger@0.15.2\tpi-campaign\n'


class Setup(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix='pi-setup-test-')
        self.home = Path(self.scratch.name)
        self.state = self.home / 'state'
        bin_ = self.home / 'bin'
        assets = self.home / '.local/share/openbsd/pi'
        for d in (self.state, bin_, assets):
            d.mkdir(parents=True)
        (bin_ / 'npm').write_text(NPM)
        (bin_ / 'npm').chmod(0o755)
        (assets / 'check.py').write_text(CHECK)
        (assets / 'settings.json').write_text(SETTINGS.read_text())
        (assets / 'packages').write_text(PACKAGES)
        self.assets = assets
        self.app = self.home / '.local/share/vertrice-pi'
        self.agent = self.home / '.config/pi'
        self.notice = self.home / '.local/state/vertrice/notices/pi'
        self.log = self.state / 'log'
        self.env = dict(os.environ, XDG_STATE_HOME=str(self.home / '.local/state'), HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / '.config'),
                        XDG_DATA_HOME=str(self.home / '.local/share'), XDG_CACHE_HOME=str(self.home / '.cache'), PATH=f'{bin_}:/bin:/usr/bin:/usr/local/bin',
                        STATE=str(self.state))

    def tearDown(self):
        self.scratch.cleanup()

    def setup(self, *args):
        return subprocess.run([sys.executable, str(SETUP), *args], env=self.env, capture_output=True, text=True)

    def selected(self):
        return json.loads((self.app / 'current/installation.json').read_text())['version']

    def test_install_then_up_to_date(self):
        r = self.setup('--version', '1.0.0')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.selected(), '1.0.0')
        self.assertTrue(os.access(self.app / 'current/node_modules/.bin/pi', os.X_OK))
        self.assertIn('--ignore-scripts', self.log.read_text())
        self.assertIn('audit signatures', self.log.read_text())
        self.assertEqual(json.loads((self.agent / 'settings.json').read_text())['shellPath'], '/bin/ksh')
        self.log.unlink()
        self.assertIn('up to date', self.setup('--version', '1.0.0').stdout)
        self.assertFalse(self.log.exists())

    def test_your_settings_stay(self):
        self.agent.mkdir(parents=True)
        (self.agent / 'settings.json').write_text('{"theme": "mine"}')
        self.setup('--version', '1.0.0')
        board = str(self.app / 'current/node_modules/pi-agent-board')
        self.assertEqual(json.loads((self.agent / 'settings.json').read_text()),
                         {'theme': 'mine', 'packages': [board]}, 'Board declared once, nothing else changed')
        (self.agent / 'settings.json').write_text('{"packages": []}')
        self.setup('--version', '1.1.0')
        self.assertEqual((self.agent / 'settings.json').read_text(), '{"packages": []}', 'your packages list kept')

    def test_web_search_added_and_yours_kept(self):
        self.agent.mkdir(parents=True)
        mcp = self.agent / 'mcp.json'
        mcp.write_text('{"mcpServers": {"docs": {"url": "https://example.invalid/mcp"}}}')
        self.setup('--version', '1.0.0')
        self.assertEqual(json.loads(mcp.read_text())['mcpServers'],
                         {'docs': {'url': 'https://example.invalid/mcp'},
                          'exa': {'url': 'https://mcp.exa.ai/mcp', 'exposure': 'direct'}})
        mcp.write_text('{"mcpServers": {"exa": {"enabled": false}}}')
        self.setup('--version', '1.1.0')
        self.assertEqual(mcp.read_text(), '{"mcpServers": {"exa": {"enabled": false}}}', 'your exa entry kept')

    def test_packages_native_build_and_check(self):
        self.assertEqual(self.setup('--version', '1.0.0').returncode, 0)
        log = self.log.read_text()
        self.assertIn('--ignore-scripts', log)
        self.assertIn('pi-agent-board@0.2.5 pi-messenger@0.15.2', log)
        self.assertIn('rebuild node-pty', log)
        self.assertIn('rebuild env: /usr/local gmake', log)
        modules = (self.app / 'current').resolve() / 'node_modules'
        self.assertEqual((self.state / 'check').read_text(),
                         f'{modules}/.bin/pi {modules}/pi-agent-board {modules}/pi-messenger')
        self.assertEqual(json.loads((self.app / 'current/installation.json').read_text())['packages'],
                         {'pi-agent-board': '0.2.5', 'pi-messenger': '0.15.2'})
        (self.state / 'fail-native').touch()
        (self.assets / 'packages').write_text(PACKAGES.replace('0.2.5', '0.2.6'))
        self.assertEqual(self.setup('--version', '1.0.0').returncode, 1, 'a package update rebuilds')
        self.assertIn('building node-pty fails', self.notice.read_text())
        self.assertIn('staying on 1.0.0', self.notice.read_text())

    def test_new_release_keeps_previous_only(self):
        for v in ('1.0.0', '1.1.0', '1.2.0'):
            self.assertEqual(self.setup('--version', v).returncode, 0)
        kept = {json.loads((g / 'installation.json').read_text())['version'] for g in (self.app / 'generations').iterdir()}
        self.assertEqual(kept, {'1.1.0', '1.2.0'})

    def test_failures_keep_current_and_say_why(self):
        self.setup('--version', '1.0.0')
        for fail, why in (('fail-install', 'npm install fails'), ('fail-signatures', 'signatures do not verify'),
                          ('fail-check', 'fails its check')):
            (self.state / fail).touch()
            self.assertEqual(self.setup('--version', '2.0.0').returncode, 1)
            self.assertEqual(self.selected(), '1.0.0')
            self.assertIn(why, self.notice.read_text())
            self.assertIn('staying on 1.0.0', self.notice.read_text())
            (self.state / fail).unlink()
        self.assertEqual(len(list((self.app / 'generations').iterdir())), 1, 'failed generation kept')
        self.assertEqual(self.setup('--version', '2.0.0').returncode, 0)
        self.assertFalse(self.notice.exists())

    def test_never_an_older_release(self):
        os.environ.update(HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / '.config'), XDG_DATA_HOME=str(self.home / '.local/share'), XDG_STATE_HOME=str(self.home / '.local/state'), PATH=self.env['PATH'], STATE=str(self.state))
        module = runpy.run_path(str(SETUP))
        g = module['main'].__globals__
        g['published'] = lambda package=None: {'9.0.0': '2000-01-01T00:00:00Z'}
        g['assets'] = self.assets
        tried = []
        def build(version, gen, extras):
            tried.append(version)
            raise RuntimeError(f'{version}: npm install fails')
        g['build'] = build
        self.assertEqual(module['main']([]), 1)
        self.assertEqual(tried, ['9.0.0'])
        self.assertIn('not installed', self.notice.read_text())

    def test_unreadable_registry_keeps_current_quietly(self):
        os.environ.update(HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / '.config'), XDG_DATA_HOME=str(self.home / '.local/share'), XDG_STATE_HOME=str(self.home / '.local/state'), PATH=self.env['PATH'], STATE=str(self.state))
        g = runpy.run_path(str(SETUP))['main'].__globals__
        def offline(package=None):
            raise OSError('offline')
        g['published'] = offline
        g['installed'] = lambda: {}
        self.assertEqual(g['main']([]), 1)
        self.assertIn('cannot read the registry', self.notice.read_text())
        self.notice.unlink()
        g['installed'] = lambda: {'version': '1.0.0'}
        self.assertEqual(g['main']([]), 0)
        self.assertFalse(self.notice.exists(), 'a passing network fault is not a warning')

    def test_package_without_week_old_release(self):
        os.environ.update(HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / '.config'))
        g = runpy.run_path(str(SETUP))['main'].__globals__
        g['assets'] = self.assets
        (self.assets / 'packages').write_text('pi-agent-board\tsettings\nnew-pkg\tpi-campaign\n')
        g['published'] = lambda package=None: {'1.0.0': '2026-11-28T00:00:00Z'}
        g['installed'] = lambda: {'packages': {'pi-agent-board': '0.2.5'}}
        now = datetime.datetime(2026, 11, 29, tzinfo=datetime.timezone.utc)
        self.assertEqual(g['package_versions'](now), {'pi-agent-board': '0.2.5'})

    def rollback(self):
        return subprocess.run([sys.executable, str(ROLLBACK), 'pi'], env=self.env, capture_output=True, text=True)

    def test_rollback_skips_that_release_until_a_newer_one(self):
        r = self.rollback()
        self.assertEqual(r.returncode, 1)
        self.assertIn('not installed', r.stderr)
        self.setup('--version', '1.0.0')
        r = self.rollback()
        self.assertEqual(r.returncode, 1)
        self.assertIn('no generation before 1.0.0 is kept', r.stderr)
        self.setup('--version', '1.1.0')
        r = self.rollback()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('back on 1.0.0, from 1.1.0', r.stdout)
        self.assertIn('may not read in 1.0.0', r.stdout)
        self.assertEqual(self.selected(), '1.0.0')
        pi = subprocess.run([str(self.app / 'current/node_modules/.bin/pi')], capture_output=True, text=True)
        self.assertEqual(pi.stdout, 'pi\n', 'the previous generation runs')
        r = self.rollback()
        self.assertEqual(r.returncode, 1, 'the generation kept is the skipped one')
        self.assertIn('no generation before 1.0.0 is kept', r.stderr)
        os.environ.update(HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / '.config'), XDG_DATA_HOME=str(self.home / '.local/share'), XDG_STATE_HOME=str(self.home / '.local/state'), PATH=self.env['PATH'], STATE=str(self.state))
        g = runpy.run_path(str(SETUP))['main'].__globals__
        g['assets'] = self.assets
        g['published'] = lambda package=None: {'1.0.0': '2000-01-01T00:00:00Z', '1.1.0': '2000-01-02T00:00:00Z'}
        self.log.unlink()
        self.assertEqual(g['main']([]), 0)
        self.assertEqual(self.selected(), '1.0.0', 'the skipped release came back')
        self.assertNotIn('npm', self.log.read_text() if self.log.exists() else '')
        g['published'] = lambda package=None: {'1.0.0': '2000-01-01T00:00:00Z', '1.1.0': '2000-01-02T00:00:00Z',
                                               '1.2.0': '2000-01-03T00:00:00Z'}
        self.assertEqual(g['main']([]), 0)
        self.assertEqual(self.selected(), '1.2.0', 'a newer release is taken')
        kept = {json.loads((g / 'installation.json').read_text())['version'] for g in (self.app / 'generations').iterdir()}
        self.assertEqual(kept, {'1.0.0', '1.2.0'}, 'the rolled-back generation, current before this one, is kept')
        self.assertFalse((self.app / 'skip').exists(), 'the skip ends with a newer release')

    def test_release_age(self):
        newest = runpy.run_path(str(SETUP))['newest_release']
        now = datetime.datetime(2026, 11, 29, tzinfo=datetime.timezone.utc)
        times = {'created': '2020-01-01T00:00:00Z', '1.7.0': '2026-11-27T16:58:41Z', '1.6.1': '2026-11-25T13:41:09Z',
                 '1.6.0': '2026-11-20T11:09:15Z', '1.10.0-beta.1': '2026-01-01T00:00:00Z', '1.5.2': '2026-11-10T12:24:55Z'}
        self.assertEqual(newest(now, times), '1.6.0')


if __name__ == '__main__':
    unittest.main()
