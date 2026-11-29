import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[4]


def git(directory, *args, data=None, env=None):
    return subprocess.run(
        ['git', '-C', str(directory), *args], input=data,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, env=env,
    ).stdout


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    env = {key: value for key, value in os.environ.items()
           if not key.startswith('GIT_')}
    paths = {os.fsdecode(path) for path in git(
        ROOT, 'ls-files', '-co', '--exclude-standard', '-z', env=env,
    ).split(b'\0') if path}
    paths = {path for path in paths
             if (ROOT / path).is_file() or (ROOT / path).is_symlink()}
    require(paths, 'no candidate files')
    with tempfile.TemporaryDirectory(prefix='vertrice-selection-') as scratch:
        repo = Path(scratch)
        git(repo, 'init', '-q', env=env)
        empty = git(repo, 'hash-object', '-w', '--stdin', data=b'', env=env).strip()
        records = b''.join(b'100644 ' + empty + b'\t' + os.fsencode(path) + b'\0'
                           for path in sorted(paths))
        git(repo, 'update-index', '-z', '--index-info', data=records, env=env)
        selected = {}
        for name, manifest in (
            ('openbsd', '.local/share/openbsd/sparse-checkout'),
            ('mac', '.local/share/darwin/sparse-checkout'),
            ('repo', '.local/share/vertrice/repo-only'),
        ):
            git(repo, 'sparse-checkout', 'set', '--no-cone', '--stdin',
                data=(ROOT / manifest).read_bytes(), env=env)
            selected[name] = {os.fsdecode(record[2:]) for record in git(
                repo, 'ls-files', '-t', '-z', env=env,
            ).split(b'\0') if record.startswith(b'H ')}
    require(paths == set.union(*selected.values()),
            'unclassified: ' + repr(sorted(paths - set.union(*selected.values()))))
    for machine in ('openbsd', 'mac'):
        require(not selected[machine] & selected['repo'],
                machine + ' installs repo-only: ' +
                repr(sorted(selected[machine] & selected['repo'])))
    require(not any(path.startswith(('.local/share/openbsd/', '.local/bin/openbsd/'))
                    for path in selected['mac']), 'Mac installs OpenBSD assets')
    # Pi loads ~/.config/pi as a whole: the OpenBSD home takes all of it.
    pi = {path for path in paths if path.startswith(('.config/pi/', '.agents/skills/'))}
    require(pi and pi <= selected['openbsd'], 'Pi resources not installed: ' + repr(sorted(pi - selected['openbsd'])))
    for path in paths:
        if path.startswith(('.local/share/openbsd/crush/', '.local/share/openbsd/pi/')):
            require(path in selected['openbsd'], 'native build asset excluded: ' + path)
        if path.startswith('.local/share/openbsd/mail/mutt-wizard/'):
            require(path in selected['openbsd'], 'mail build/license asset excluded: ' + path)
        if path.startswith('.config/crush/'):
            require(path in selected['openbsd'],
                    'Crush resource excluded from OpenBSD: ' + path)
        if path.startswith('.local/share/vertrice/tests/') or path == 'AGENTS.md':
            require(path in selected['repo'], 'developer file not repo-only: ' + path)
    print('PASS candidate selection: {} files, {} of them Pi resources'.format(len(paths), len(pi)))


if __name__ == '__main__':
    main()
