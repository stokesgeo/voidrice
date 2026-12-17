#!/usr/bin/env python3
"""vertrice-opencode-setup with its network and builds replaced: which release
it picks, how it installs a bun.lock, which Node it uses or builds, what it
selects, keeps, prunes and reports. Nothing is fetched or built."""
import base64
import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import subprocess
import tarfile
import tempfile
import unittest

SETUP = Path(__file__).resolve().parents[4] / '.local/bin/openbsd/vertrice-opencode-setup'


def tgz(files):
    """An npm tarball: files under package/."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w:gz') as tar:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo('package/' + name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return out.getvalue()


def integrity(data):
    return 'sha512-' + base64.b64encode(hashlib.sha512(data).digest()).decode()


class Setup(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix='opencode-setup-test-')
        self.home = Path(self.scratch.name)
        self.assets = self.home / '.local/share/openbsd/opencode'
        self.assets.mkdir(parents=True)
        for name in ('opencode.patch', 'node.patch', 'opentui.patch', 'node-pty.patch', 'build.mjs', 'check.py'):
            (self.assets / name).write_text(name + '\n')
        self.bin = self.home / 'bin'
        self.bin.mkdir()
        self.log = self.home / 'log'
        (self.bin / 'doas').write_text(f'#!/bin/sh\necho "doas $*" >>{self.log}\n')
        (self.bin / 'doas').chmod(0o755)
        self.saved = dict(os.environ)
        for name in ('XDG_STATE_HOME', 'XDG_CONFIG_HOME'):
            os.environ.pop(name, None)
        os.environ.update(HOME=str(self.home), PATH=f'{self.bin}:/bin:/usr/bin:/usr/local/bin')
        self.g = runpy.run_path(str(SETUP))['main'].__globals__
        self.g['NODES'] = self.home / 'nodes'
        self.app = self.home / '.local/share/vertrice-opencode'
        self.notice = self.home / '.local/state/vertrice/notices/opencode'

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.saved)
        self.scratch.cleanup()

    # --- releases ---

    def test_release_age_and_component_tags(self):
        now = datetime.datetime(2026, 11, 29, tzinfo=datetime.timezone.utc)
        rel = lambda tag, day, pre=False: {'tag_name': tag, 'published_at': f'2026-11-{day:02d}T00:00:00Z',
                                           'draft': False, 'prerelease': pre}
        listed = [rel('v2.4.3', 29), rel('v2.4.0', 23), rel('v2.3.2', 18), rel('v1.19.6', 17),
                  rel('process-daemon-v0.6.0', 16), rel('v2.3.1', 18), rel('v2.9.0', 1, pre=True)]
        self.assertEqual(self.g['newest_release'](now, listed), 'v2.3.2')
        self.assertIsNone(self.g['newest_release'](now, [rel('v2.4.3', 29)]))

    # --- bun.lock ---

    def lock(self):
        """A small bun.lock: the CLI workspace needs a, which needs b@2 nested
        under it while the top b is b@1; c only for Linux; a workspace link
        with a devDependency; a patched package; the root's own tooling
        (not needed by the CLI) only through that devDependency."""
        self.tarballs = {}

        def pkg(ident, meta=None, files=None):
            data = tgz(files or {'package.json': json.dumps({'name': ident.rsplit('@', 1)[0]}), 'index.js': ident})
            self.tarballs[ident] = data
            return [ident, '', meta or {}, integrity(data)]
        return {
            'lockfileVersion': 1,
            'workspaces': {
                '': {'name': 'root', 'devDependencies': {'tooling': '1'}},
                'packages/cli': {'name': '@x/cli', 'dependencies': {'a': '1', '@x/util': 'workspace:*', 'c': '1'},
                                 'devDependencies': {'vite': '7'}},
                'packages/util': {'name': '@x/util', 'dependencies': {'b': '1'}, 'devDependencies': {'tooling': '1'}},
            },
            'patchedDependencies': {'b@1.0.0': 'patches/b.patch'},
            'packages': {
                '@x/cli': ['@x/cli@workspace:packages/cli'],
                '@x/util': ['@x/util@workspace:packages/util'],
                'a': pkg('a@1.0.0', {'dependencies': {'b': '2'}}),
                'a/b': pkg('b@2.0.0'),
                'b': pkg('b@1.0.0', files={'package.json': '{}', 'index.js': 'old\n'}),
                'c': pkg('c@1.0.0', {'os': ['linux']}),
                '@x/cli/vite': pkg('vite@7.0.0'),
                'vite': pkg('vite@8.0.0'),
                'tooling': pkg('tooling@1.0.0'),
            },
        }

    def test_closure_resolves_like_bun(self):
        packages, workspaces = self.g['closure'](self.lock(), 'packages/cli')
        self.assertEqual(packages, ['@x/cli/vite', 'a', 'a/b', 'b', 'tooling'])
        self.assertEqual(workspaces, ['packages/cli', 'packages/util'])
        path = self.g['lock_path']
        self.assertEqual(path(self.lock(), '@x/cli/vite'), Path('packages/cli/node_modules/vite'))
        self.assertEqual(path(self.lock(), 'a/b'), Path('node_modules/a/node_modules/b'))

    def test_install_packages_checks_and_patches(self):
        lock = self.lock()
        src = self.home / 'src'
        (src / 'packages/cli').mkdir(parents=True)
        (src / 'packages/util').mkdir(parents=True)
        (src / 'patches').mkdir()
        (src / 'patches/b.patch').write_text('--- a/index.js\n+++ b/index.js\n@@ -1 +1 @@\n-old\n+patched\n')
        urls = {}
        for ident, data in self.tarballs.items():
            name, version = ident.rsplit('@', 1)
            urls[f'https://registry.npmjs.org/{name}/-/{name}-{version}.tgz'] = data
        self.g['fetch'] = lambda url: urls[url]
        self.g['install_packages'](src, lock)
        self.assertEqual((src / 'node_modules/a/node_modules/b/index.js').read_text(), 'b@2.0.0')
        self.assertEqual((src / 'node_modules/b/index.js').read_text(), 'patched\n')
        self.assertEqual((src / 'packages/cli/node_modules/vite/index.js').read_text(), 'vite@7.0.0')
        self.assertFalse((src / 'node_modules/c').exists(), 'a Linux-only package')
        self.assertEqual(os.readlink(src / 'node_modules/@x/util'), '../../packages/util')

    def test_install_packages_refuses_a_changed_tarball(self):
        lock = self.lock()
        src = self.home / 'src'
        src.mkdir()
        self.g['fetch'] = lambda url: tgz({'index.js': 'tampered'})
        with self.assertRaisesRegex(RuntimeError, 'integrity'):
            self.g['install_packages'](src, lock)

    # --- Node ---

    def test_node_system_when_new_enough(self):
        versions = {'/usr/local/bin/node': '27.0.0'}
        self.g['node_version'] = lambda node: versions.get(node)
        self.assertEqual(self.g['node_runtime']('26.4.0'), ('/usr/local/bin/node', 'system'))
        versions['/usr/local/bin/node'] = None  # no FFI, or too old
        self.g['node_sums'] = lambda v: {f'node-v{v}.tar.xz': 'ab' * 32}
        self.g['NODE_BUILD'] = self.home / 'missing'
        with self.assertRaisesRegex(RuntimeError, 'needs a build'):
            self.g['node_runtime']('26.4.0')
        sha = self.g['sha256']
        ident = '26.4.0-' + sha(' '.join(['ab' * 32, sha(b'node.patch\n'), *self.g['CONFIGURE']]).encode())[:12]
        built = self.home / 'nodes' / ident / 'node'
        built.parent.mkdir(parents=True)
        built.write_text('')
        self.assertEqual(self.g['node_runtime']('26.4.0'), (str(built), ident), 'a built Node is reused')

    def test_node_build_needs_its_directory(self):
        self.g['node_version'] = lambda node: None
        self.g['node_sums'] = lambda v: {f'node-v{v}.tar.xz': 'ab' * 32}
        self.g['NODE_BUILD'] = self.home / 'missing'
        with self.assertRaisesRegex(RuntimeError, 'run vertrice-install'):
            self.g['node_runtime']('26.4.0')

    def test_node_patch_change_means_another_node(self):
        self.g['node_version'] = lambda node: None
        self.g['node_sums'] = lambda v: {f'node-v{v}.tar.xz': 'ab' * 32}
        self.g['NODE_BUILD'] = self.home / 'missing'
        sha = self.g['sha256']
        (self.assets / 'node.patch').write_text('one\n')
        ident = '26.4.0-' + sha(' '.join(['ab' * 32, sha(b'one\n'), *self.g['CONFIGURE']]).encode())[:12]
        built = self.home / 'nodes' / ident / 'node'
        built.parent.mkdir(parents=True)
        built.write_text('')
        self.assertEqual(self.g['node_runtime']('26.4.0'), (str(built), ident), 'the Node built with this patch')
        (self.assets / 'node.patch').write_text('two\n')
        with self.assertRaisesRegex(RuntimeError, 'needs a build'):
            self.g['node_runtime']('26.4.0')  # not the Node built with the other patch

    # --- selection ---

    def stub_build(self, fail=()):
        def build(tag, work):
            if tag in fail:
                raise RuntimeError(f'{tag}: the bundle does not build')
            dist = work / 'dist'
            dist.mkdir()
            (dist / 'opencode.mjs').write_text(tag)
            return dist, {'tag': tag, 'recipe': self.g['recipe'](), 'node': f'26.4.0-{tag[1]:0>12}'}
        self.g['build'] = build

    def selected(self):
        return json.loads((self.app / 'current/installation.json').read_text())['tag']

    def test_select_keep_previous_prune_nodes(self):
        self.stub_build()
        (self.home / 'nodes').mkdir()
        for n in ('26.4.0-000000000001', '26.4.0-000000000002', '26.4.0-000000000003', 'other'):
            (self.home / 'nodes' / n).mkdir()
        for tag in ('v1.0.0', 'v2.0.0', 'v3.0.0'):
            self.log.unlink(missing_ok=True)
            self.assertEqual(self.g['main'](['--tag', tag]), 0)
        self.assertEqual(self.selected(), 'v3.0.0')
        kept = sorted(json.loads((g / 'installation.json').read_text())['tag'] for g in (self.app / 'generations').iterdir())
        self.assertEqual(kept, ['v2.0.0', 'v3.0.0'])
        removed = [line.split()[-1] for line in self.log.read_text().splitlines()]
        self.assertIn('26.4.0-000000000001', removed)
        self.assertNotIn('26.4.0-000000000002', removed)
        self.assertNotIn('26.4.0-000000000003', removed)
        self.assertNotIn('other', removed)

    def rollback(self):
        return subprocess.run([sys.executable, str(SETUP.parent / 'vertrice-rollback'), 'opencode'],
                              capture_output=True, text=True)

    def test_rollback_skips_that_release_until_a_newer_one(self):
        self.stub_build()
        (self.home / 'nodes').mkdir()
        for n in ('26.4.0-000000000001', '26.4.0-000000000002', '26.4.0-000000000003'):
            (self.home / 'nodes' / n).mkdir()
        r = self.rollback()
        self.assertEqual(r.returncode, 1)
        self.assertIn('not installed', r.stderr)
        self.g['main'](['--tag', 'v1.0.0'])
        r = self.rollback()
        self.assertEqual(r.returncode, 1)
        self.assertIn('no generation before v1.0.0 is kept', r.stderr)
        self.g['main'](['--tag', 'v2.0.0'])
        r = self.rollback()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('back on v1.0.0, from v2.0.0', r.stdout)
        self.assertIn('may not read in v1.0.0', r.stdout)
        self.assertEqual(self.selected(), 'v1.0.0')
        self.assertEqual((self.app / 'current/opencode.mjs').read_text(), 'v1.0.0', 'the previous generation is whole')
        r = self.rollback()
        self.assertEqual(r.returncode, 1, 'the generation kept is the skipped one')
        self.assertIn('no generation before v1.0.0 is kept', r.stderr)
        release = lambda tag: {'tag_name': tag, 'published_at': '2000-01-01T00:00:00Z', 'draft': False, 'prerelease': False}
        self.g['releases'] = lambda: [release('v2.0.0'), release('v1.0.0')]
        self.log.unlink(missing_ok=True)
        self.assertEqual(self.g['main']([]), 0)
        self.assertEqual(self.selected(), 'v1.0.0', 'the skipped release came back')
        self.assertFalse(self.log.exists(), 'pruned on a run that built nothing')
        self.g['releases'] = lambda: [release('v3.0.0'), release('v2.0.0')]
        self.assertEqual(self.g['main']([]), 0)
        self.assertEqual(self.selected(), 'v3.0.0', 'a newer release is taken')
        kept = sorted(json.loads((g / 'installation.json').read_text())['tag'] for g in (self.app / 'generations').iterdir())
        self.assertEqual(kept, ['v1.0.0', 'v3.0.0'], 'the rolled-back generation, current before this one, is kept')
        removed = [line.split()[-1] for line in self.log.read_text().splitlines()]
        self.assertEqual(removed, ['26.4.0-000000000002'], "only the skipped release's Node is removed")
        self.assertFalse((self.app / 'skip').exists(), 'the skip ends with a newer release')

    def test_up_to_date_and_recipe_change(self):
        self.stub_build()
        self.g['main'](['--tag', 'v1.0.0'])
        gen = os.readlink(self.app / 'current')
        self.assertEqual(self.g['main'](['--tag', 'v1.0.0']), 0)
        self.assertEqual(os.readlink(self.app / 'current'), gen, 'rebuilt while up to date')
        (self.assets / 'opentui.patch').write_text('changed\n')
        self.g['main'](['--tag', 'v1.0.0'])
        self.assertNotEqual(os.readlink(self.app / 'current'), gen, 'a changed patch did not rebuild')

    def test_failure_keeps_current_and_says_why(self):
        self.stub_build(fail=('v2.0.0',))
        self.g['main'](['--tag', 'v1.0.0'])
        self.assertEqual(self.g['main'](['--tag', 'v2.0.0']), 1)
        self.assertEqual(self.selected(), 'v1.0.0')
        self.assertIn('v2.0.0: the bundle does not build (staying on v1.0.0)', self.notice.read_text())
        self.assertEqual(len(list(self.app.glob('setup-*'))), 0, 'work left behind')
        self.stub_build()
        self.g['main'](['--tag', 'v2.0.0'])
        self.assertFalse(self.notice.exists())

    def test_a_patch_failure_goes_to_repair(self):
        self.stub_build()
        self.g['main'](['--tag', 'v1.0.0'])
        failed = self.g['Failed']
        asked = []

        def build(tag, work):
            raise failed(f'{tag}: opencode.patch does not apply', 'apply', 'error: patch failed')
        self.g['build'] = build
        self.g['mend'] = lambda tag, failure: asked.append((tag, failure.step)) or 'Pi left no patch'
        self.assertEqual(self.g['main'](['--tag', 'v2.0.0']), 1)
        self.assertEqual(asked, [('v2.0.0', 'apply')])
        self.assertIn('v2.0.0: opencode.patch does not apply; repair failed: Pi left no patch (staying on v1.0.0)',
                      self.notice.read_text())
        self.assertEqual(len(list(self.app.glob('setup-*'))), 0, 'work left behind')
        # The repair's own proof build (--patch) never repairs again.
        candidate = self.home / 'candidate.patch'
        candidate.write_text('repaired\n')
        self.assertEqual(self.g['main'](['--tag', 'v2.0.0', '--patch', str(candidate)]), 1)
        self.assertEqual(len(asked), 1)
        self.assertIn('does not apply (staying on v1.0.0)', self.notice.read_text())
        # A repair that succeeds leaves no notice.
        self.g['mend'] = lambda tag, failure: None
        self.assertEqual(self.g['main'](['--tag', 'v2.0.0']), 0)
        self.assertFalse(self.notice.exists())

    def test_the_recipe_follows_the_patches_built(self):
        recipe = self.g['recipe']
        before = recipe()
        candidate = self.home / 'proof/opentui.patch'
        candidate.parent.mkdir()
        candidate.write_text('repaired\n')
        self.g['chosen']['opentui.patch'] = candidate
        self.assertNotEqual(recipe(), before, 'a candidate is part of the recipe')
        (self.assets / 'opentui.patch').write_text('repaired\n')
        self.assertEqual(recipe(), self.g['recipe']())
        del self.g['chosen']['opentui.patch']
        self.assertEqual(recipe(), self.g['recipe'](), 'the installed patch, once it is the candidate')

    def part(self, name='node', patch='node.patch', strip=0):
        def fresh(dest):
            (dest / 'tree').mkdir()
            return dest / 'tree'
        return self.g['part'](name, '26.4.0', patch, strip, fresh, 'gmake')

    def test_a_part_step_that_fails_names_its_patch(self):
        part = self.part('opentui', 'opentui.patch', 1)
        with self.assertRaises(self.g['Failed']) as caught:
            self.g['step'](part, 'build', 'OpenTUI 26.4.0 does not build', 'sh', '-c', 'echo error: no ABI; exit 3')
        self.assertEqual((caught.exception.patch, caught.exception.step), ('opentui.patch', 'build'))
        self.assertIn('error: no ABI', caught.exception.output)
        self.g['step'](part, 'build', 'never', 'true')

    def test_every_patch_goes_to_repair_unless_it_is_being_proved(self):
        self.stub_build()
        self.g['main'](['--tag', 'v1.0.0'])
        failed, asked = self.g['Failed'], []
        part = self.part()

        def build(tag, work):
            raise failed(f'Node 26.4.0: node.patch does not apply', 'apply', 'Hunk #1 FAILED', part)
        self.g['build'] = build
        self.g['mend'] = lambda tag, failure: asked.append(failure.patch) or 'Pi left no patch'
        self.assertEqual(self.g['main'](['--tag', 'v2.0.0']), 1)
        self.assertEqual(asked, ['node.patch'])
        self.assertIn('node.patch does not apply; repair failed: Pi left no patch', self.notice.read_text())
        # Proving a repaired opencode.patch, a failing node.patch is still repaired...
        candidate = self.home / 'proof/opencode.patch'
        candidate.parent.mkdir()
        candidate.write_text('repaired\n')
        self.g['main'](['--tag', 'v2.0.0', '--patch', str(candidate)])
        self.assertEqual(asked, ['node.patch'] * 2)
        # ...but never the one being proved.
        node = self.home / 'proof/node.patch'
        node.write_text('repaired\n')
        self.assertEqual(self.g['main'](['--tag', 'v2.0.0', '--patch', str(candidate), '--patch', str(node)]), 1)
        self.assertEqual(len(asked), 2)
        self.assertEqual(self.g['chosen'], {'opencode.patch': candidate, 'node.patch': node})

    def test_mend_gives_the_repair_a_fresh_copy_and_the_proof(self):
        self.app.mkdir(parents=True)
        state = self.home / 'repair-state'
        state.mkdir()
        repair = self.home / 'repair'
        repair.write_text(f'import shutil, sys\nopen("{state}/args", "w").write("\\n".join(sys.argv[1:]))\n'
                          f'shutil.copy(sys.argv[8], "{state}/checks.md")\nsys.exit(1)\n')
        self.g['REPAIR'] = repair
        (self.assets / 'checks.md').write_text('## opencode.patch\n\nTypeScript.\n\n## node.patch\n\nNode.\n')
        candidate = self.home / 'opencode.patch'
        candidate.write_text('repaired\n')
        self.g['chosen']['opencode.patch'] = candidate
        failure = self.g['Failed']('Node 26.4.0 does not build', 'build', 'error', self.part())
        self.g['run'] = lambda *a, **k: None  # no clone: a Part brings its own copy
        self.assertEqual(self.g['mend']('v2.0.0', failure), 'failed')
        args = (state / 'args').read_text().split('\n')
        self.assertEqual(args[:4], ['-p', '0', 'node', '26.4.0'])
        self.assertTrue(args[4].endswith('/tree'), args[4])
        self.assertEqual(args[5], str(self.assets / 'node.patch'))
        self.assertEqual(args[8:], ['--', sys.executable, str(SETUP.resolve()), '--tag', 'v2.0.0',
                                    '--patch', str(candidate), '--patch'])
        page = (state / 'checks.md').read_text()
        self.assertIn('## Checks\n\nNode.', page)
        self.assertNotIn('TypeScript', page)
        self.assertIn('```\ngmake\n```', page)
        self.assertFalse(list(self.app.glob('repair-*')), 'work left behind')

    def test_never_an_older_release(self):
        self.stub_build(fail=('v9.0.0',))
        self.g['releases'] = lambda: [{'tag_name': 'v9.0.0', 'published_at': '2000-01-01T00:00:00Z',
                                       'draft': False, 'prerelease': False}]
        self.assertEqual(self.g['main']([]), 1)
        self.assertFalse((self.app / 'current').exists(), 'fell back to an older release')

    def test_unreadable_releases_keep_current_quietly(self):
        self.stub_build()
        def offline():
            raise OSError('offline')
        self.g['releases'] = offline
        self.assertEqual(self.g['main']([]), 1)
        self.assertIn('cannot read releases', self.notice.read_text())
        self.assertEqual(self.g['main'](['--tag', 'v1.0.0']), 0)
        self.assertEqual(self.g['main']([]), 0)
        self.assertFalse(self.notice.exists(), 'a passing network fault is not a warning')

    # --- ~/.agents ---

    def test_links_agents_md_and_keeps_the_owners(self):
        self.stub_build()
        link = self.home / '.config/opencode/AGENTS.md'
        self.g['main'](['--tag', 'v1.0.0'])
        self.assertEqual(os.readlink(link), str(self.home / '.agents/AGENTS.md'))
        link.unlink()
        link.write_text('mine\n')
        self.g['main'](['--tag', 'v1.0.0'])
        self.assertEqual(link.read_text(), 'mine\n', 'replaced the owner\'s AGENTS.md')

    def test_chooses_exa_for_web_search_and_keeps_the_owners_choice(self):
        self.stub_build()
        config = self.home / '.config/opencode/opencode.json'
        config.parent.mkdir(parents=True)
        config.write_text('{"model": "mine"}')
        self.g['main'](['--tag', 'v1.0.0'])
        self.assertEqual(json.loads(config.read_text()), {'model': 'mine', 'websearch': {'provider': 'exa'}})
        config.write_text('{"websearch": false}')
        self.g['main'](['--tag', 'v1.0.0'])
        self.assertEqual(json.loads(config.read_text()), {'websearch': False}, 'replaced the owner\'s choice')


if __name__ == '__main__':
    unittest.main()
