#!/usr/bin/env python3
"""Hash-gated, ordinary-user offline source wheel builder (not an installer).

Usage: rebuild.py --recipe /absolute/recipe.json --recipe-sha256 HEX
                 --out /absolute/private/new-output [--check]

The owner/PM must qualify and provision inputs before this command. No environment
is created, repaired or populated here. A recipe is JSON with these fields:
  format: 1
  lock: {path: absolute uv.lock, sha256: hex}
  python: {path: absolute build interpreter, sha256: hex}
  installer: {path: absolute qualified pip wheel, sha256: hex}
  inventories: {build_environment, toolchain, native_prefix, cargo_home}
  rust: false (default); true copies the frozen Cargo cache for Rust builds.
For non-Rust builds cargo_home may be an empty manifested directory.
Each inventory is {path: absolute directory, files: snapshot(directory)}. Use
snapshot() from this module to capture ALL regular files and file symlinks; it
records bytes, modes and symlink targets. Directory symlinks are refused. External
symlink targets are byte-bound, but their containing trees are not implied inputs.
  build_dependencies: {distribution_name: exact_version, ...}
This is an owner-qualified declaration, NOT an automatically resolved backend
closure. Its installed bytes must be in build_environment. Missing dynamic build
requirements fail; do not enable isolation or fetch to make them succeed.
  environment: {PATH: explicit tool directories, ...}
Only the build/link variables in ENV_KEYS are accepted. Include native prefix
include/lib, OpenSSL, pkg-config and Rust paths explicitly; none are inherited.
  packages: [{name, version, sdist: {path, sha256}, requires: [PEP517 requirements],
              edits: [{file: relative path, before: hex, old: text, new: text,
                       after: hex}]}]
requires must exactly match the sdist's build-system.requires. Source edits are
optional exact, hash-bound substitutions. In particular the historical
pillow-heif absolute libheif link adjustment must be supplied explicitly for the
qualified native prefix (libheif 1.23.7); it is not guessed or made portable here.

--check hashes inputs without executing them. Builds require OpenBSD pledge with
no socket/network promises, inherited by backend subprocesses. The error promise
makes denied operations recoverable ENOSYS errors rather than terminating the
process. Child descriptors other than redirected standard streams are closed.
pip uses no index,
no dependency installs, no isolation or cache; Cargo is offline using a private
copy of the manifested cache. This is not a filesystem sandbox: qualified source
and tools can still write ordinary-user files. Receipts establish a new source to
wheel chain, not retroactive provenance for old wheels or bit reproducibility.
Each command owns a new session/process group. Timeout, interruption or SIGTERM
cancellation kills that exact group and waits for the direct child, with bounded
pipe draining. Qualified descendants must not detach into another session/group;
this is not containment for adversarial tools. SIGKILL of this controller cannot
run cleanup. Failure retains private output for inspection; output is never reused.
"""
import argparse
import ctypes
import copy
import hashlib
import json
import os
import resource
from pathlib import Path, PurePosixPath
import shutil
import signal
import threading
import stat
import subprocess
import sys
import tarfile
import tomllib
import zipfile
from email.parser import BytesParser


ENV_KEYS = {
    'PATH', 'CC', 'CXX', 'AR', 'RANLIB', 'CFLAGS', 'CPPFLAGS', 'CXXFLAGS',
    'LDFLAGS', 'RUSTFLAGS', 'PKG_CONFIG', 'PKG_CONFIG_PATH',
    'PKG_CONFIG_LIBDIR', 'LD_LIBRARY_PATH', 'OPENSSL_LIB_DIR',
    'OPENSSL_INCLUDE_DIR', 'OPENSSL_NO_VENDOR', 'LIBHEIF_ROOT',
    'CARGO_BUILD_JOBS', 'SOURCE_DATE_EPOCH',
}
ROLES = {'build_environment', 'toolchain', 'native_prefix', 'cargo_home'}


def digest(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()


def absolute(value):
    path = Path(value)
    if not path.is_absolute() or '..' in path.parts:
        raise ValueError('absolute normalized path required: ' + str(path))
    return path


def snapshot(root):
    root = absolute(root)
    if not root.is_dir():
        raise ValueError('inventory root is not a directory')
    result = {}
    for path in sorted(root.rglob('*')):
        mode = path.lstat().st_mode
        if path.is_symlink() and path.is_dir():
            raise ValueError('inventory contains a directory symlink: ' + str(path))
        if stat.S_ISDIR(mode):
            continue
        if not path.is_file():
            raise ValueError('inventory contains a non-file: ' + str(path))
        result[path.relative_to(root).as_posix()] = {
            'sha256': digest(path), 'mode': stat.S_IMODE(path.stat().st_mode),
            'link': os.readlink(path) if path.is_symlink() else None,
        }
    return result


def bound_file(row):
    path = absolute(row['path'])
    if digest(path) != row['sha256']:
        raise ValueError('input checksum mismatch: ' + str(path))
    return path


def stage_file(row, directory, filename):
    source = absolute(row['path'])
    target = directory / filename
    with source.open('rb') as incoming, target.open('xb') as outgoing:
        shutil.copyfileobj(incoming, outgoing)
    if digest(target) != row['sha256']:
        raise ValueError('staged input checksum mismatch: ' + str(source))
    return {'path': str(target), 'sha256': row['sha256']}


def canonical(name):
    return name.lower().replace('_', '-').replace('.', '-')


def validate(recipe):
    if recipe['format'] != 1 or set(recipe['inventories']) != ROLES:
        raise ValueError('recipe requires all four input inventories, format 1')
    lock = tomllib.loads(bound_file(recipe['lock']).read_text())
    bound_file(recipe['python'])
    installer = bound_file(recipe['installer'])
    if not installer.name.endswith('.whl'):
        raise ValueError('installer must be a qualified pip wheel')
    for role, row in recipe['inventories'].items():
        if (not row['files'] and role != 'cargo_home') or snapshot(row['path']) != row['files']:
            raise ValueError('input inventory mismatch or empty: ' + role)
    if not recipe['build_dependencies']:
        raise ValueError('explicit qualified build dependencies required')
    if set(recipe['environment']) - ENV_KEYS or not recipe['environment'].get('PATH'):
        raise ValueError('explicit PATH and only allowed build environment keys required')
    seen = set()
    if not recipe['packages']:
        raise ValueError('no source packages')
    for package in recipe['packages']:
        key = (canonical(package['name']), package['version'])
        if key in seen:
            raise ValueError('duplicate package')
        seen.add(key)
        candidates = [p for p in lock['package']
                      if (canonical(p['name']), p.get('version')) == key]
        source = bound_file(package['sdist'])
        if len(candidates) != 1 or candidates[0].get('sdist', {}).get('hash') != 'sha256:' + package['sdist']['sha256']:
            raise ValueError('sdist is not the exact locked source: ' + source.name)
        if not isinstance(package['requires'], list):
            raise ValueError('explicit backend requirements required')
    return recipe


def safe_extract(archive, destination):
    with tarfile.open(archive) as stream:
        members = stream.getmembers()
        seen = set()
        for member in members:
            path = PurePosixPath(member.name)
            if (path.is_absolute() or '..' in path.parts or '\\' in member.name
                    or not path.parts or not (member.isfile() or member.isdir())
                    or path.as_posix() in seen):
                raise ValueError('unsafe or duplicate sdist member: ' + member.name)
            seen.add(path.as_posix())
        roots = {PurePosixPath(m.name).parts[0] for m in members}
        if len(roots) != 1:
            raise ValueError('sdist must have one top-level directory')
        destination.mkdir(mode=0o700)
        stream.extractall(destination, filter='data')
    root = destination / roots.pop()
    if not root.is_dir():
        raise ValueError('sdist root is not a directory')
    return root


def pledge_offline():
    if not sys.platform.startswith('openbsd'):
        raise ValueError('native builds require OpenBSD network-denying pledge')
    libc = ctypes.CDLL(None, use_errno=True)
    promises = b'stdio rpath wpath cpath fattr flock proc exec prot_exec vminfo getpw tty error'
    if libc.pledge(promises, promises) != 0:
        raise OSError(ctypes.get_errno(), 'pledge failed')


def run_offline(command, **kwargs):
    wrapper = [sys.executable, '-I', '-B', str(Path(__file__).resolve()),
               '--offline-exec']
    timeout = kwargs.pop('timeout', None)
    check = kwargs.pop('check', False)
    if kwargs.pop('capture_output', False):
        if 'stdout' in kwargs or 'stderr' in kwargs:
            raise ValueError('capture_output conflicts with stdout/stderr')
        kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if any(key in kwargs for key in ('start_new_session', 'process_group', 'preexec_fn', 'close_fds')):
        raise ValueError('offline process ownership controls cannot be overridden')
    previous = None
    if threading.current_thread() is threading.main_thread():
        previous = signal.getsignal(signal.SIGTERM)
        def cancel(signum, frame):
            raise InterruptedError('offline build cancelled by SIGTERM')
        signal.signal(signal.SIGTERM, cancel)
    process = None
    try:
        process = subprocess.Popen(wrapper + command, close_fds=True,
                                   start_new_session=True, **kwargs)
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                for stream in (process.stdout, process.stderr):
                    if stream is not None:
                        stream.close()
                process.wait(timeout=5)
            raise
        result = subprocess.CompletedProcess(wrapper + command, process.returncode, stdout, stderr)
        if check:
            result.check_returncode()
        return result
    finally:
        if previous is not None:
            signal.signal(signal.SIGTERM, previous)


def environment(recipe, out):
    env = dict(recipe['environment'])
    env.update({
        'HOME': str(out / 'home'), 'TMPDIR': str(out / 'tmp'), 'LANG': 'C',
        'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONNOUSERSITE': '1',
        'PIP_CONFIG_FILE': '/dev/null', 'PIP_NO_INDEX': '1',
        'PIP_DISABLE_PIP_VERSION_CHECK': '1', 'PIP_NO_CACHE_DIR': '1',
        'CARGO_NET_OFFLINE': 'true', 'CARGO_HOME': str(out / 'cargo'),
        'CARGO_TARGET_DIR': str(out / 'target'), 'RUSTUP_OFFLINE': '1',
    })
    return env


def wheel_identity(path, package):
    with zipfile.ZipFile(path) as wheel:
        names = [name for name in wheel.namelist() if name.endswith('.dist-info/METADATA')]
        if len(names) != 1:
            raise ValueError('wheel must have one METADATA')
        metadata = BytesParser().parsebytes(wheel.read(names[0]))
        if canonical(metadata['Name']) != canonical(package['name']) or metadata['Version'] != package['version']:
            raise ValueError('built wheel identity does not match locked package')


def build(recipe, out, recipe_hash):
    if not sys.platform.startswith('openbsd'):
        raise ValueError('build requires OpenBSD; --check does not')
    out = absolute(out)
    parent = out.parent.stat()
    if (out.parent.resolve() != out.parent or parent.st_uid != os.getuid()
            or stat.S_IMODE(parent.st_mode) != 0o700):
        raise ValueError('output parent must be user-owned, mode 0700, without symlinks')
    out.mkdir(mode=0o700)
    for name in ('home', 'tmp', 'wheels'):
        (out / name).mkdir(mode=0o700)
    (out / 'recipe.json').write_text(json.dumps(recipe, indent=2) + '\n')
    original_recipe = recipe
    recipe = copy.deepcopy(recipe)
    inputs = out / 'inputs'
    inputs.mkdir(mode=0o700)
    recipe['lock'] = stage_file(recipe['lock'], inputs, 'uv.lock')
    recipe['installer'] = stage_file(recipe['installer'], inputs, 'pip.whl')
    for index, package in enumerate(recipe['packages']):
        package['sdist'] = stage_file(package['sdist'], inputs, str(index) + '.tar.gz')
    validate(recipe)
    if recipe.get('rust', False):
        cargo = recipe['inventories']['cargo_home']
        shutil.copytree(cargo['path'], out / 'cargo', symlinks=False)
        expected = copy.deepcopy(cargo['files'])
        for row in expected.values():
            row['link'] = None
        if snapshot(out / 'cargo') != expected:
            raise ValueError('staged cargo inventory mismatch')
    else:
        (out / 'cargo').mkdir(mode=0o700)
    env = environment(recipe, out)
    probe = '''import importlib.metadata as m, json, sys
from packaging.requirements import Requirement
expected, requirements = json.loads(sys.argv[1])
for name, version in expected.items():
    if m.version(name) != version:
        raise ValueError('build dependency version mismatch: ' + name)
for text in requirements:
    r = Requirement(text)
    if (r.marker is None or r.marker.evaluate()) and not r.specifier.contains(m.version(r.name)):
        raise ValueError('unsatisfied source build requirement: ' + text)
'''
    requirements = [requirement for p in recipe['packages'] for requirement in p['requires']]
    run_offline([recipe['python']['path'], '-I', '-B', '-c', probe,
                    json.dumps([recipe['build_dependencies'], requirements])],
                   cwd=out, env=env, check=True, timeout=60,
                   )
    receipts = []
    for index, package in enumerate(recipe['packages']):
        archive = bound_file(package['sdist'])
        root = safe_extract(archive, out / ('source-' + str(index)))
        project = tomllib.loads((root / 'pyproject.toml').read_text())
        if project['build-system']['requires'] != package['requires']:
            raise ValueError('backend requirements differ from qualified declaration')
        for edit in package.get('edits', []):
            relative = PurePosixPath(edit['file'])
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('source edit path escapes source')
            path = root / relative
            if digest(path) != edit['before']:
                raise ValueError('source edit preimage mismatch')
            old, new = edit['old'].encode(), edit['new'].encode()
            data = path.read_bytes()
            if not old or data.count(old) != 1:
                raise ValueError('source edit must match exactly once')
            data = data.replace(old, new)
            if hashlib.sha256(data).hexdigest() != edit['after']:
                raise ValueError('source edit postimage mismatch')
            path.write_bytes(data)
        wheels = out / ('wheel-' + str(index))
        wheels.mkdir(mode=0o700)
        command = [recipe['python']['path'], '-I', '-B',
                   recipe['installer']['path'] + '/pip',
                   '--isolated', 'wheel', '--no-index', '--no-deps',
                   '--no-build-isolation', '--no-cache-dir', '--disable-pip-version-check',
                   '--wheel-dir', str(wheels), str(root)]
        with (out / ('build-' + str(index) + '.log')).open('xb') as log:
            run_offline(command, cwd=root, env=env, stdout=log,
                           stderr=subprocess.STDOUT, check=True, timeout=3600,
                           )
        produced = list(wheels.iterdir())
        if len(produced) != 1 or produced[0].suffix != '.whl' or not produced[0].is_file() or produced[0].is_symlink():
            raise ValueError('expected exactly one regular output wheel')
        wheel = produced[0]
        wheel_identity(wheel, package)
        target = out / 'wheels' / wheel.name
        if target.exists():
            raise ValueError('duplicate output wheel')
        wheel.rename(target)
        receipts.append({'name': package['name'], 'version': package['version'],
                         'sdist_sha256': package['sdist']['sha256'],
                         'filename': target.name, 'sha256': digest(target),
                         'edits': package.get('edits', []), 'command': command})
    validate(original_recipe)
    receipt = {'format': 1, 'recipe_sha256': recipe_hash,
               'builder_sha256': digest(Path(__file__)), 'wheels': receipts,
               'network_policy': 'pledge denies inet/unix/dns capabilities across exec; error promise returns ENOSYS for denied operations; nonstandard descriptors closed',
               'claim': 'fresh builds consume staged hash-verified lock, installer and sdists; interpreter, backend, native and toolchain inputs are owner-controlled pre/post scan snapshots, not immutable consumption proof; not historical provenance, bit-reproducibility or runtime admission'}
    with (out / 'receipt.json').open('x') as stream:
        stream.write(json.dumps(receipt, indent=2) + '\n')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--recipe', type=Path, required=True)
    parser.add_argument('--recipe-sha256', required=True)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if os.getuid() == 0 or os.geteuid() != os.getuid():
        raise ValueError('run as an ordinary user')
    data = absolute(args.recipe).read_bytes()
    if hashlib.sha256(data).hexdigest() != args.recipe_sha256:
        raise ValueError('recipe checksum mismatch')
    recipe = validate(json.loads(data))
    if args.check:
        print('PASS input hashes and exact locked sdists; backend closure remains owner-qualified')
    elif args.out is None:
        parser.error('--out is required for builds')
    else:
        receipt = build(recipe, args.out, args.recipe_sha256)
        print('PASS built', len(receipt['wheels']), 'fresh source wheels; no installation or runtime admission')


if __name__ == '__main__':
    try:
        if len(sys.argv) > 2 and sys.argv[1] == '--offline-exec':
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            pledge_offline()
            os.execvpe(sys.argv[2], sys.argv[2:], os.environ)
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, tarfile.TarError, zipfile.BadZipFile) as error:
        sys.exit('hermes rebuild: ' + str(error))
