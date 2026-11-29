import argparse
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch


parser = argparse.ArgumentParser()
parser.add_argument('--source', required=True)
args = parser.parse_args()
source = Path(args.source).resolve()
if not sys.platform.startswith('openbsd'):
    sys.exit('native OpenBSD is required; no platform simulation')
sys.path.insert(0, str(source))
from pm.store import current_target
from pm import cli
from hermes_cli.update_contract import evaluate_update_admission


def forbidden(*args, **kwargs):
    raise AssertionError('managed operation crossed refusal boundary')


with patch('pm.store._native_machine', forbidden), patch('pm.store._is_bionic_libc', forbidden), patch('pm.store._is_musl_libc', forbidden):
    try:
        current_target()
    except RuntimeError as error:
        assert 'unsupported platform' in str(error)
    else:
        raise AssertionError('OpenBSD was classified as a managed target')

from pm.install import store_first_path
from pm.user_facing import user_facing_path
with patch('pm.install._lockfile', forbidden), patch('pm.install.current_target', forbidden):
    path = ':/usr/local/bin::/bin:'
    assert store_first_path(path) == path
    assert user_facing_path(path) == path

with patch('hermes_cli.image_provenance.read_image_provenance', forbidden):
    refusal = evaluate_update_admission(source)
    assert refusal.code == 'unsupported-platform'

with patch('pm.runtime.is_runtime', forbidden), patch('pm.runtime.run_cli', forbidden):
    for command in (['install'], ['install', 'python', '--target', 'linux-x64'],
                    ['repair'], ['doctor', '--repair'], ['environment', 'probe'],
                    ['update'], ['env'], ['status'], ['gc']):
        assert cli.main(command) == 2, command
    for command in (['--help'], ['install', '--help']):
        try:
            cli.main(command)
        except SystemExit as error:
            assert error.code == 0
        else:
            raise AssertionError('help did not exit through argparse')

for command in (['install'], ['install', 'python', '--target', 'linux-x64'],
                ['repair'], ['doctor', '--repair']):
    result = subprocess.run([sys.executable, '-I', '-S', '-B', '-c',
                             'import sys; sys.path.insert(0, sys.argv.pop(1)); from pm.cli import main; raise SystemExit(main())',
                             str(source), *command], capture_output=True, text=True, timeout=30)
    assert result.returncode == 2, result.stderr
    assert 'unsupported on OpenBSD' in result.stderr
    assert 'Traceback' not in result.stderr
print('PASS native target, update admission and PM dispatch refusals; four real module entrypoints')
