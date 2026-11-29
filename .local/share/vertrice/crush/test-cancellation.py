#!/usr/local/bin/python3
"""Deterministic wrapper-PID-only signals; synthetic HOME and harmless child."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

os.umask(0o077)
root = Path(sys.argv[1])
root.mkdir()
source = Path(sys.argv[2]).read_text()
needle = 'system) executable=/usr/local/bin/crush ;;'
assert source.count(needle) == 1


def until(predicate):
    deadline = time.monotonic() + 10
    while not predicate():
        assert time.monotonic() < deadline, 'timed out'
        time.sleep(0.02)


results = []
for sig in [signal.SIGTERM, signal.SIGINT]:
    base = root / sig.name
    base.mkdir()
    work = base / 'workspace'
    work.mkdir()
    # No auth files exist in this profile.
    profile = base / 'profile'
    (profile / 'data/crush').mkdir(parents=True)
    fake = base / 'fake-crush'
    # Gate termination to prove the lock persists until the child has exited.
    fake.write_text('''#!/usr/local/bin/python3
import os, pathlib, signal, time
root = pathlib.Path(__file__).parent
def publish(name, value):
    temporary = root / (name + '.tmp')
    temporary.write_text(str(value))
    temporary.replace(root / name)
signal.signal(signal.SIGTERM, lambda s, f: publish('signal', s))
signal.signal(signal.SIGINT, lambda s, f: publish('signal', s))
publish('pid', os.getpid())
while not (root / 'release').exists():
    time.sleep(0.02)
(root / 'exited').write_text('normal exit after signal')
''')
    fake.chmod(0o700)
    launcher = base / 'launcher'
    launcher.write_text(source.replace(needle, 'system) executable="' + str(fake) + '" ;;'))
    launcher.chmod(0o700)
    env = dict(os.environ, VERTRICE_CRUSH_PROFILE=str(profile))
    name = 'cancel-' + sig.name
    lock = Path(env['HOME']) / '.local/state/vertrice/crush-work' / name / 'lock'
    with (base / 'stdout').open('wb') as out, (base / 'stderr').open('wb') as err:
        p = subprocess.Popen([str(launcher), 'unattended', str(work), name, '-'],
                             env=env, stdin=subprocess.PIPE, stdout=out, stderr=err,
                             start_new_session=True)
        child = None
        try:
            p.stdin.write(b'Harmless cancellation fixture only.\n')
            p.stdin.close()
            until(lambda: (base / 'pid').exists())
            child = int((base / 'pid').read_text())
            assert lock.is_dir()
            os.kill(p.pid, sig)  # Deliberately NOT a process-group signal.
            until(lambda: (base / 'signal').exists())
            assert int((base / 'signal').read_text()) == sig
            assert p.poll() is None
            assert lock.is_dir()
            os.kill(child, 0)
            (base / 'release').touch()
            rc = p.wait(timeout=10)
            assert rc == 128 + sig, rc
            assert (base / 'exited').exists()
            try:
                os.kill(child, 0)
            except ProcessLookupError:
                pass
            else:
                raise AssertionError('child still live or unreaped')
            assert not lock.exists()
            results.append({'signal': sig.name, 'wrapper_pid': p.pid, 'child_pid': child,
                            'wrapper_exit': rc, 'wrapper_only_signal': True,
                            'lock_held_until_release': True, 'child_reaped': True,
                            'lock_removed': True})
        finally:
            if p.poll() is None:
                (base / 'release').touch()
                if child is not None:
                    os.kill(child, signal.SIGTERM)
                p.kill()
                p.wait()
(root / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
print(json.dumps(results), flush=True)
