import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile

ROOTS = ('opencode.mjs', 'assets', 'node_modules')
PINS = json.loads(Path(__file__).with_name('pins.json').read_text())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def checked_path(path):
    require('..' not in Path(path).parts, 'parent traversal')
    path = Path(os.path.abspath(path))
    for part in [*reversed(path.parents), path]:
        require(not part.is_symlink(), f'symlink path: {part}')
    return path


def regular(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
            f'not a single-link regular file: {path}')
    require(not stat.S_IMODE(info.st_mode) & 0o7000, f'special mode: {path}')
    return info


def read_file(path):
    regular(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'changed input')
        return stream.read()


def inventory(source):
    source = checked_path(source)
    require(source.is_dir(), 'source must be a directory')
    records = {}

    def visit(path):
        info = path.lstat()
        mode = stat.S_IMODE(info.st_mode)
        name = path.relative_to(source).as_posix()
        require(not mode & 0o7000, f'special mode: {name}')
        if stat.S_ISDIR(info.st_mode):
            records[name] = {'type': 'dir', 'mode': mode}
            for child in sorted(path.iterdir()):
                visit(child)
        else:
            data = read_file(path)
            records[name] = {'type': 'file', 'mode': mode,
                             'size': len(data), 'sha256': digest(data)}

    for name in ROOTS:
        visit(source / name)
    require(records['opencode.mjs']['type'] == 'file', 'entry must be a file')
    require(all(records[x]['type'] == 'dir' for x in ROOTS[1:]), 'missing roots')
    return records


def admit(records):
    require(digest(encoded(records)) == PINS['treeSha256'], 'retained tree pin mismatch')
    require(records['opencode.mjs']['sha256'] == PINS['entrySha256'], 'entry mismatch')


def runtime():
    path = checked_path(PINS['nodePath'])
    require(digest(read_file(path)) == PINS['nodeSha256'], 'private Node pin mismatch')
    require(os.access(path, os.X_OK), 'private Node is not executable')


def copy_tree(source, target, records):
    target.mkdir(mode=0o700)
    dirs = []
    for name, record in sorted(records.items(), key=lambda item: (item[0].count('/'), item[0])):
        dest = target / name
        if record['type'] == 'dir':
            dest.mkdir(mode=0o700)
            dirs.append((dest, record['mode']))
        else:
            data = read_file(source / name)
            require(len(data) == record['size'] and digest(data) == record['sha256'],
                    f'input changed: {name}')
            with dest.open('xb') as stream:
                stream.write(data)
            dest.chmod(record['mode'])
    for dest, mode in reversed(dirs):
        dest.chmod(mode)
    require(inventory(target) == records, 'staged copy mismatch')


@contextlib.contextmanager
def stage_for(destination):
    destination = checked_path(destination)
    require(destination.parent.is_dir(), 'destination parent must already exist')
    info = destination.parent.stat()
    require(info.st_uid == os.getuid() and not stat.S_IMODE(info.st_mode) & 0o022,
            'destination parent must be owned and not group/world writable')
    parent_fd = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(parent_fd, fcntl.LOCK_EX)
        require(not os.path.lexists(destination), f'destination exists: {destination}')
        stage = Path(tempfile.mkdtemp(prefix='.retained-', dir=destination.parent))
        try:
            yield stage, destination
        finally:
            shutil.rmtree(stage)
    finally:
        os.close(parent_fd)


def publish_directory(staged, destination):
    require(not os.path.lexists(destination), 'destination collision')
    os.rename(staged, destination)


def export(source, launcher, destination):
    source, launcher = checked_path(source), checked_path(launcher)
    records = inventory(source)
    admit(records)
    launch = read_file(launcher)
    require(digest(launch) == PINS['launcherSha256'], 'launcher pin mismatch')
    mode = stat.S_IMODE(regular(launcher).st_mode)
    with stage_for(destination) as (stage, dest):
        payload = stage / 'export'
        payload.mkdir(mode=0o700)
        copy_tree(source, payload / 'bundle', records)
        (payload / 'launcher').write_bytes(launch)
        (payload / 'launcher').chmod(mode)
        manifest = {'version': PINS['version'], 'records': records,
                    'launcherMode': mode, 'pins': PINS}
        (payload / 'manifest.json').write_bytes(encoded(manifest) + b'\n')
        verify(payload)
        publish_directory(payload, dest)
    return len(records)


def verify(artifact):
    artifact = checked_path(artifact)
    require({p.name for p in artifact.iterdir()} == {'bundle', 'launcher', 'manifest.json'},
            'unexpected export member')
    manifest = json.loads(read_file(artifact / 'manifest.json'))
    require(manifest['version'] == '2.3.0' and manifest['pins'] == PINS, 'unsupported pins')
    bundle = checked_path(artifact / 'bundle')
    require({p.name for p in bundle.iterdir()} == set(ROOTS), 'unexpected bundle root')
    records = inventory(artifact / 'bundle')
    admit(records)
    require(manifest['records'] == records, 'manifest mismatch')
    require(digest(read_file(artifact / 'launcher')) == PINS['launcherSha256'], 'launcher mismatch')
    require(stat.S_IMODE(regular(artifact / 'launcher').st_mode) == manifest['launcherMode'],
            'launcher mode mismatch')
    require(manifest['launcherMode'] & 0o100 and not manifest['launcherMode'] & ~0o755,
            'unsafe launcher mode')
    return manifest


def install(artifact, destination):
    artifact = checked_path(artifact)
    manifest = verify(artifact)
    runtime()
    destination = checked_path(destination)
    require(destination.name == '2.3.0' and destination.parent.name == 'opencode' and
            destination.parent.parent.name == 'lib' and
            destination.parent.parent.parent.name == '.local', 'destination must be HOME/.local/lib/opencode/2.3.0')
    with stage_for(destination) as (stage, dest):
        copy_tree(artifact / 'bundle', stage / 'bundle', manifest['records'])
        publish_directory(stage / 'bundle', dest)


def private_dir(path):
    if not os.path.lexists(path):
        path.mkdir(mode=0o700)
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and
            stat.S_IMODE(info.st_mode) == 0o700, f'not a private directory: {path}')


def profile(home):
    home = checked_path(home)
    require((home / '.local/share').is_dir(), 'HOME/.local/share must already exist')
    base = home / '.local/share/opencode-openbsd'
    checked_path(base)
    private_dir(base)
    for part in ('home', 'tmp', 'config', 'data', 'cache', 'state', 'runtime', 'workspace'):
        private_dir(base / part)
    private_dir(base / 'config/opencode')
    service = base / 'config/opencode/service.json'
    require(not os.path.lexists(service), 'service.json exists; left untouched')
    fd = os.open(service, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write('{"disabled":true}\n')


def publish(artifact, home):
    artifact, home = checked_path(artifact), checked_path(home)
    manifest = verify(artifact)
    runtime()
    require(inventory(home / '.local/lib/opencode/2.3.0') == manifest['records'], 'installed bundle mismatch')
    dest = home / '.local/bin/openbsd/opencode'
    with stage_for(dest) as (stage, dest):
        path = stage / 'launcher'
        launch = read_file(artifact / 'launcher')
        require(digest(launch) == PINS['launcherSha256'], 'launcher changed during publication')
        path.write_bytes(launch)
        path.chmod(manifest['launcherMode'])
        os.link(path, dest, follow_symlinks=False)


def main():
    parser = argparse.ArgumentParser(description='Pinned 2.3.0 retained-artifact handoff; no fetch/build/runtime execution')
    commands = parser.add_subparsers(dest='command', required=True)
    p = commands.add_parser('export')
    p.add_argument('--source', required=True)
    p.add_argument('--launcher', required=True)
    p.add_argument('--destination', required=True)
    for name in ('verify', 'install', 'publish'):
        p = commands.add_parser(name)
        p.add_argument('--artifact', required=True)
        if name == 'install':
            p.add_argument('--destination', required=True)
        if name == 'publish':
            p.add_argument('--home', required=True)
    p = commands.add_parser('profile')
    p.add_argument('--home', required=True)
    args = vars(parser.parse_args())
    command = args.pop('command')
    try:
        result = globals()[command](**args)
        print(f'{command}: OK' + (f' ({result} records)' if isinstance(result, int) else ''))
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.exit(1, f'{command}: {error}\n')


if __name__ == '__main__':
    main()
