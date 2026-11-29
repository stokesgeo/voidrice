#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
import tempfile


ASSETS = Path(__file__).resolve().parent
INERT_DIRS = ('tests', 'tests-js', 'website', 'evals', '.github', 'nix', 'docker',
              'apps', 'ui-tui', 'web', 'scripts')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def manifest(root):
    result = {}
    pending = [(root, '')]
    while pending:
        directory, prefix = pending.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                info = entry.stat(follow_symlinks=False)
                name = prefix + entry.name
                if stat.S_ISDIR(info.st_mode):
                    pending.append((entry.path, name + '/'))
                    continue
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise ValueError('source contains a link or nonregular file')
                result[name] = {
                    'sha256': digest(Path(entry.path)),
                    'mode': '100755' if info.st_mode & 0o111 else '100644',
                }
    return result


def identity():
    pin = json.loads((ASSETS / 'source.json').read_text())
    for name, key in (('hermes.patch', 'patch_sha256'), ('source-manifest.json', 'manifest_sha256')):
        if digest(ASSETS / name) != pin[key]:
            raise ValueError('integration asset checksum mismatch: ' + name)
    if 'runtime_manifest_sha256' in pin:
        if digest(ASSETS / 'runtime-manifest.json') != pin['runtime_manifest_sha256']:
            raise ValueError('runtime manifest checksum mismatch')
        full = json.loads((ASSETS / 'source-manifest.json').read_text())
        expected = {name: value for name, value in full.items() if name.split('/', 1)[0] not in INERT_DIRS}
        if json.loads((ASSETS / 'runtime-manifest.json').read_text()) != expected:
            raise ValueError('runtime manifest differs from pinned full-source projection')
    return pin


def verify(root):
    pin = identity()
    actual = manifest(root)
    profiles = [('full', 'source-manifest.json', pin['manifest_sha256'])]
    if 'runtime_manifest_sha256' in pin:
        profiles.append(('runtime', 'runtime-manifest.json', pin['runtime_manifest_sha256']))
    for profile, filename, expected_digest in profiles:
        if actual == json.loads((ASSETS / filename).read_text()):
            if digest(root / 'uv.lock') != pin['lock_sha256']:
                raise ValueError('dependency lock mismatch')
            return dict(pin, profile=profile, verified_manifest_sha256=expected_digest, verified_files=actual)
    raise ValueError('prepared source differs from pinned manifest')


def prepare(upstream, destination, runtime=False):
    pin = identity()
    upstream, destination = Path(upstream), Path(destination)
    if not upstream.is_absolute() or not destination.is_absolute():
        raise ValueError('upstream and destination must be absolute paths')
    if destination.parent.resolve() != destination.parent or destination.name in ('.', '..'):
        raise ValueError('destination parent must not traverse symlinks')
    parent = destination.parent.stat()
    if parent.st_uid != os.getuid() or stat.S_IMODE(parent.st_mode) != 0o700:
        raise ValueError('destination parent must be owned by this user with mode 0700')
    if os.path.lexists(destination):
        raise ValueError('destination exists; refusing overwrite')
    env = {'PATH': '/bin:/usr/bin:/usr/local/bin', 'LANG': 'C',
           'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null',
           'GIT_NO_REPLACE_OBJECTS': '1', 'GIT_NO_LAZY_FETCH': '1',
           'GIT_TERMINAL_PROMPT': '0'}
    git = ['git', '--no-optional-locks', '-c', 'core.hooksPath=/dev/null',
           '-c', 'core.fsmonitor=false', '-c', 'protocol.allow=never',
           '-c', 'core.attributesFile=/dev/null', '-C', str(upstream)]
    def read(*args):
        return subprocess.check_output(git + list(args), env=env, timeout=120).decode().strip()
    if read('rev-parse', 'HEAD') != pin['commit']:
        raise ValueError('upstream HEAD is not the pinned commit')
    if read('remote', 'get-url', 'origin') not in (pin['upstream'], pin['upstream'] + '.git'):
        raise ValueError('upstream origin is not the pinned public source')
    if read('status', '--porcelain', '--untracked-files=all'):
        raise ValueError('upstream checkout must be clean; no reset or cleanup attempted')
    with tempfile.TemporaryFile() as archive:
        subprocess.run(git + ['archive', '--format=tar', pin['commit']], env=env,
                       stdout=archive, check=True, timeout=120)
        archive.seek(0)
        with tarfile.open(fileobj=archive) as entries:
            for member in entries.getmembers():
                parts = Path(member.name).parts
                if member.name.startswith('/') or '..' in parts or not (member.isfile() or member.isdir()):
                    raise ValueError('unsafe source archive member')
            destination.mkdir(mode=0o700)
            entries.extractall(destination, filter='data')
    apply_env = dict(env, GIT_CEILING_DIRECTORIES=str(destination.parent))
    subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', 'apply', '--check', str(ASSETS / 'hermes.patch')],
                   cwd=destination, env=apply_env, check=True, timeout=60)
    subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', 'apply', str(ASSETS / 'hermes.patch')],
                   cwd=destination, env=apply_env, check=True, timeout=60)
    verify(destination)
    if runtime:
        if 'runtime_manifest_sha256' not in pin:
            raise ValueError('runtime source profile is not pinned')
        for name in INERT_DIRS:
            path = destination / name
            if path.exists():
                shutil.rmtree(path) if path.is_dir() else path.unlink()
        result = verify(destination)
        if result['profile'] != 'runtime':
            raise ValueError('runtime preparation did not produce the pinned runtime profile')
    print('PASS pinned source prepared; dependencies were not built, admitted or installed')


def main():
    parser = argparse.ArgumentParser(description='Offline Hermes source preparation, not runtime installation or admission.')
    actions = parser.add_subparsers(dest='action', required=True)
    create = actions.add_parser('prepare')
    create.add_argument('--upstream', required=True)
    create.add_argument('--destination', required=True)
    create.add_argument('--runtime', action='store_true', help='new exact CLI/gateway runtime snapshot without upstream inert development trees')
    check = actions.add_parser('check')
    check.add_argument('--source', required=True)
    args = parser.parse_args()
    if os.getuid() == 0 or os.geteuid() != os.getuid():
        raise ValueError('run as an ordinary user')
    if args.action == 'prepare':
        prepare(args.upstream, args.destination, args.runtime)
    else:
        verify(Path(args.source))
        print('PASS pinned source identity; runtime admission not assessed')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, tarfile.TarError) as error:
        sys.exit('hermes prepare: ' + str(error))
