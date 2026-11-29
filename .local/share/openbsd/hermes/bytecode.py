#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import stat
import subprocess
import sys


ASSETS = Path(__file__).resolve().parent
MAX_FILES = 100000
MAX_BYTES = 8 * 1024 ** 3
MAX_RECEIPT = 32 * 1024 ** 2
INERT_SNAPSHOT_DIRS = {'tests', 'tests-js', 'website', 'evals', '.github', 'nix',
                       'docker', 'apps', 'ui-tui', 'web', 'scripts'}


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()


def identity(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def canonical(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('path must be absolute without symlinks: ' + str(path))
    return path


def private(path):
    path = canonical(path)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError('cache directory must be user-owned mode 0700: ' + str(path))
    return path


def inventory(root, links=False, cache=False):
    result = {}
    total = 0
    pending = [(root, '')]
    while pending:
        directory, prefix = pending.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                path = Path(entry.path)
                info = entry.stat(follow_symlinks=False)
                name = prefix + entry.name
                if len(result) >= MAX_FILES:
                    raise ValueError('inventory file limit exceeded')
                if cache and (info.st_uid != os.getuid() or info.st_mode & 0o022):
                    raise ValueError('untrusted cache entry: ' + name)
                if stat.S_ISLNK(info.st_mode) and links:
                    result[name] = {'link': os.readlink(path)}
                elif stat.S_ISDIR(info.st_mode):
                    result[name] = {'directory': True}
                    pending.append((path, name + '/'))
                elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                    total += info.st_size
                    if total > MAX_BYTES:
                        raise ValueError('inventory byte limit exceeded')
                    result[name] = {'sha256': digest(path), 'mode': stat.S_IMODE(info.st_mode)}
                else:
                    raise ValueError('link or nonregular inventory entry: ' + name)
    return result


def verify_source(source):
    verified = runpy.run_path(str(ASSETS / 'prepare.py'))['verify'](source)
    return ({'source_manifest_sha256': verified['verified_manifest_sha256'],
             'source_profile': verified['profile']}, verified['verified_files'])


def python_identity(python):
    python = Path(python)
    if not python.is_absolute() or not os.access(python, os.X_OK):
        raise ValueError('selected Python must be an absolute executable path')
    code = 'import sys,importlib.util,json; print(json.dumps([sys.implementation.cache_tag,importlib.util.MAGIC_NUMBER.hex(),list(sys.version_info[:2]),sys.prefix]))'
    tag, magic, version, prefix = json.loads(subprocess.check_output(
        [str(python), '-I', '-S', '-B', '-c', code], timeout=60))
    return {'path': str(python), 'resolved': str(python.resolve()),
            'sha256': digest(python), 'cache_tag': tag, 'magic': magic, 'version': version, 'prefix': prefix}


def roots(source, runtime, out):
    source, runtime, out = map(canonical, (source, runtime, out))
    paths = (source, runtime, out)
    if any(a.is_relative_to(b) for a in paths for b in paths if a != b) or len(set(paths)) != 3:
        raise ValueError('source, runtime and cache output must not overlap')
    for path in (source, runtime):
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise ValueError('source and runtime roots must be user-owned without group/other writes')
    return source, runtime, out


def bindings(source, python, runtime):
    source_identity, source_files = verify_source(source)
    runtime_files = inventory(runtime, links=True)
    interpreter = python_identity(python)
    if interpreter['prefix'] != str(runtime):
        raise ValueError('selected Python sys.prefix does not match runtime root')
    site = 'python' + '.'.join(map(str, interpreter['version'])) + '/site-packages'
    for lib in ('lib', 'lib64'):
        selected = runtime / lib / site
        if lib == 'lib64' and selected.resolve() == runtime / 'lib' / site:
            continue
        if selected.is_dir():
            canonical(selected)
            for name, item in runtime_files.items():
                if 'link' in item and (runtime / name).is_relative_to(selected):
                    raise ValueError('symlink within selected runtime site-packages: ' + name)
    return {'source': str(source), **source_identity,
            'source_inventory_sha256': identity(source_files), 'runtime': str(runtime),
            'runtime_inventory_sha256': identity(runtime_files), 'python': interpreter}, source_files, runtime_files


def prepare(source, python, runtime, out):
    source, runtime, out = roots(source, runtime, out)
    private(out.parent)
    if os.path.lexists(out):
        raise ValueError('output exists; refusing overwrite')
    before, source_files, runtime_files = bindings(source, python, runtime)
    version = before['python']['version']
    site = 'python' + '.'.join(map(str, version)) + '/site-packages'
    site_roots = [runtime / lib / site for lib in ('lib', 'lib64')
                  if (runtime / lib / site).is_dir()
                  and not (lib == 'lib64' and (runtime / lib / site).resolve() == runtime / 'lib' / site)]
    for path in site_roots:
        canonical(path)
    files = [source / name for name, item in source_files.items()
             if name.endswith('.py') and 'sha256' in item
             and name.split('/')[0] not in INERT_SNAPSHOT_DIRS]
    files += [runtime / name for name, item in runtime_files.items()
              if name.endswith('.py') and 'sha256' in item
              and any((runtime / name).is_relative_to(root) for root in site_roots)]
    if not files or not site_roots:
        raise ValueError('source Python files and runtime site-packages are required')
    if any('\n' in str(path) or '\r' in str(path) for path in files):
        raise ValueError('newline in compilation path')
    out.mkdir(mode=0o700)
    (out / 'cache').mkdir(mode=0o700)
    listing = out / 'compile-inputs'
    listing.write_text(''.join(str(path) + '\n' for path in sorted(files)))
    command = [str(python), '-I', '-S', '-B', '-X', 'pycache_prefix=' + str(out / 'cache'),
               '-m', 'compileall', '-q', '-f', '--invalidation-mode', 'checked-hash', '-o', '0', '-i', str(listing)]
    subprocess.run(command, check=True, timeout=600)
    mapping_code = 'import importlib.util,json,sys; print(json.dumps([importlib.util.cache_from_source(p.rstrip("\\n"), optimization="") for p in open(sys.argv[1])]))'
    expected = json.loads(subprocess.check_output(
        [str(python), '-I', '-S', '-B', '-X', 'pycache_prefix=' + str(out / 'cache'),
         '-c', mapping_code, str(listing)], timeout=60))
    listing.unlink()
    after, _, _ = bindings(source, python, runtime)
    if before != after:
        raise ValueError('source, runtime or interpreter changed during compilation')
    caches = inventory(out / 'cache', cache=True)
    generated = [item for item in caches.values() if 'sha256' in item]
    actual = {str(out / 'cache' / name) for name, item in caches.items() if 'sha256' in item}
    if actual != set(expected) or len(generated) != len(files):
        raise ValueError('compilation cache paths differ from selected inputs')
    for name, item in caches.items():
        if 'sha256' in item:
            with (out / 'cache' / name).open('rb') as stream:
                header = stream.read(8)
            if header != bytes.fromhex(before['python']['magic']) + b'\x03\x00\x00\x00':
                raise ValueError('cache is not checked-hash bytecode')
    receipt = dict(before, format=1, cache_prefix=str(out / 'cache'), compiled_files=len(files), cache=caches)
    raw = encoded(receipt)
    if len(raw) > MAX_RECEIPT:
        raise ValueError('cache receipt byte limit exceeded')
    (out / 'receipt.json').write_bytes(raw)
    os.chmod(out / 'receipt.json', 0o600)
    return digest(out / 'receipt.json')


def validate(source, python, runtime, out, receipt_sha256):
    source, runtime, out = roots(source, runtime, out)
    private(out)
    if not isinstance(receipt_sha256, str) or len(receipt_sha256) != 64 or any(c not in '0123456789abcdef' for c in receipt_sha256):
        raise ValueError('explicit lowercase receipt SHA256 is required')
    if set(os.listdir(out)) != {'cache', 'receipt.json'}:
        raise ValueError('unexpected cache output inventory')
    private(out / 'cache')
    receipt_path = out / 'receipt.json'
    info = receipt_path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid() or info.st_mode & 0o022 or info.st_size > MAX_RECEIPT:
        raise ValueError('untrusted cache receipt')
    raw = receipt_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != receipt_sha256:
        raise ValueError('cache receipt SHA256 mismatch')
    receipt = json.loads(raw)
    current, _, _ = bindings(source, python, runtime)
    expected_keys = set(current) | {'format', 'cache_prefix', 'compiled_files', 'cache'}
    if set(receipt) != expected_keys or receipt['format'] != 1 or any(receipt[key] != value for key, value in current.items()):
        raise ValueError('cache identity mismatch')
    if receipt['cache_prefix'] != str(out / 'cache') or receipt['cache'] != inventory(out / 'cache', cache=True):
        raise ValueError('cache inventory mismatch')
    return str(out / 'cache')


def main():
    parser = argparse.ArgumentParser(description='Offline, separately staged checked-hash bytecode; no runtime admission.')
    actions = parser.add_subparsers(dest='action', required=True)
    create = actions.add_parser('prepare')
    for key in ('source', 'python', 'runtime', 'out'):
        create.add_argument('--' + key, required=True)
    args = parser.parse_args()
    if os.getuid() == 0 or os.geteuid() != os.getuid():
        raise ValueError('run as an ordinary user')
    print(prepare(args.source, args.python, args.runtime, args.out))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        sys.exit('hermes bytecode: ' + str(error))
