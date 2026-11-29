#!/usr/bin/env python3
import hashlib
import os
from pathlib import Path
import platform
import runpy
import stat
import subprocess
import sys
import tomllib


ASSETS = Path(__file__).resolve().parent


def private(path, create=False):
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('private path must be absolute without symlinks: ' + str(path))
    if create and not path.exists():
        path.mkdir(mode=0o700)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError('private directory must be user-owned mode 0700: ' + str(path))


def library(path):
    if path.resolve() != path:
        raise ValueError('native library paths must not traverse symlinks')
    for directory in (path, *path.parents):
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid not in (0, os.getuid()) or info.st_mode & 0o022:
            raise ValueError('untrusted native library directory: ' + str(directory))


def configuration():
    config_home = Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home() / '.config')))
    file = config_home / 'vertrice/hermes.toml'
    info = file.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1 or info.st_mode & 0o022:
        raise ValueError('untrusted external-runtime configuration')
    config = tomllib.loads(file.read_text())
    required = {'source', 'python', 'libraries', 'state', 'runtime'}
    if set(config) not in (required, required | {'cache', 'cache_sha256'}):
        raise ValueError('configuration requires source, python, libraries, state, runtime and optional cache/cache_sha256 pair')
    if 'cache' in config and (not isinstance(config['cache'], str) or not Path(config['cache']).is_absolute()):
        raise ValueError('cache must be an absolute path')
    for key in required - {'libraries'}:
        if not isinstance(config[key], str) or not Path(config[key]).is_absolute():
            raise ValueError(key + ' must be an absolute path')
    libraries = config['libraries']
    if not isinstance(libraries, list) or not libraries or any(not isinstance(item, str) or not Path(item).is_absolute() or ':' in item for item in libraries):
        raise ValueError('libraries must be a nonempty array of absolute directory paths')
    for item in libraries:
        library(Path(item))
    if not os.access(config['python'], os.X_OK):
        raise ValueError('external Python is missing or not executable')
    paths = [Path(config[key]).resolve() for key in ('source', 'state', 'runtime')]
    if any(left.is_relative_to(right) for index, left in enumerate(paths)
           for other, right in enumerate(paths) if index != other):
        raise ValueError('source, state and runtime must not overlap')
    return config


def launch(config, args, check=False):
    if not sys.platform.startswith('openbsd') or platform.machine() != 'amd64':
        raise ValueError('this external-runtime integration requires OpenBSD amd64')
    source, state, runtime = (Path(config[key]) for key in ('source', 'state', 'runtime'))
    if 'cache' not in config:
        runpy.run_path(str(ASSETS / 'prepare.py'))['verify'](source)
    private(state)
    private(runtime)
    if state.parent.name == 'profiles':
        raise ValueError('profile-shaped state changes the effective dependency root')
    for item in config['libraries']:
        library(Path(item))
    key = hashlib.sha256(str(source.resolve()).encode()).hexdigest()[:16]
    if os.path.lexists(state / 'installs' / key):
        raise ValueError('PM dependency state exists for this source; external runtime ownership is ambiguous')
    temp = runtime / 'tmp'
    private(temp, create=True)
    theme = os.environ.get('HERMES_TERMINAL_THEME_FILE', str(Path.home() / '.cache/theme'))
    env = {key: os.environ[key] for key in ('TERM', 'COLORTERM', 'DISPLAY', 'XAUTHORITY', 'LANG', 'LC_ALL', 'COLORFGBG', 'HERMES_LIGHT', 'HERMES_TUI_LIGHT', 'HERMES_TUI_THEME', 'HERMES_TUI_BACKGROUND') if key in os.environ}
    env.update(HOME=str(state), HERMES_HOME=str(state), HERMES_RUNTIME_DIR=str(runtime),
               HERMES_TERMINAL_THEME_FILE=theme, HERMES_DISABLE_LAZY_INSTALLS='1',
               PYTHONDONTWRITEBYTECODE='1', TMPDIR=str(temp),
               LD_LIBRARY_PATH=':'.join(config['libraries']),
               PATH='/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin', SHELL='/usr/local/bin/bash')
    python_args = [config['python'], '-B']
    if 'cache' in config:
        cache = runpy.run_path(str(ASSETS / 'bytecode.py'))['validate'](
            source, Path(config['python']), Path(config['python']).parent.parent,
            Path(config['cache']), config['cache_sha256'])
        python_args.extend(['-X', 'pycache_prefix=' + cache])
    if check:
        code = "import sys; assert sys.version_info[:2] == (3, 14); assert sys.prefix != sys.base_prefix; import pydantic_core, jiter, resvg_py, watchfiles, cryptography, pillow_heif; from cryptography.hazmat.backends.openssl.backend import backend; print(sys.version); print(backend.openssl_version_text()); print(pillow_heif.libheif_info()); assert pillow_heif.libheif_info()['libheif'] == '1.23.7'"
        subprocess.run([*python_args, '-I', '-c', code], env=env, check=True, timeout=120)
        print('PASS external native imports and HEIF backend; not build provenance, provider or dashboard acceptance')
    else:
        os.execve(config['python'], [*python_args, str(source / 'hermes'), *args], env)


def main():
    if os.getuid() == 0 or os.geteuid() != os.getuid():
        raise ValueError('run as an ordinary user')
    args = sys.argv[1:]
    check = args == ['--vertrice-check']
    launch(configuration(), args, check)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        sys.exit('hermes: ' + str(error))
