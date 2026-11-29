#!/bin/sh
# No model requests. Evidence directory must be new and absolute.
set -eu
umask 077
[ "$#" -eq 1 ] || exit 2
base=$1
case $base in /*) ;; *) exit 2 ;; esac
mkdir "$base"
assets=$(CDPATH='' cd -- "$(dirname "$0")" && pwd -P)
source=$assets/../../../../.local/bin/vertrice-crush
# The default "system" runtime is /usr/local/bin/crush, which an OpenBSD install
# need not have (vertrice-crush-setup makes the packaged one). These checks must
# fail before any runtime starts, so point "system" at a fake that records a run.
launcher=$base/vertrice-crush
sed "s|^system) executable=/usr/local/bin/crush ;;|system) executable=$base/fake-crush ;;|" "$source" > "$launcher"
grep -q "^system) executable=$base/fake-crush ;;" "$launcher"
chmod 700 "$launcher"
printf '#!/bin/sh\n: > "%s"\nexit 97\n' "$base/crush-ran" > "$base/fake-crush"
chmod 700 "$base/fake-crush"
# No saved profile or authentication is read, even for setup checks.
HOME=$base/home
export HOME
VERTRICE_CRUSH_PROFILE=$HOME/profile
export VERTRICE_CRUSH_PROFILE
mkdir -p "$HOME/.local/share/vertrice" "$HOME/profile/data/crush"
cp -R "$assets" "$HOME/.local/share/vertrice/crush"
name=launcher-test-$$
state=$HOME/.local/state/vertrice/crush-work/$name
mkdir "$base/work" "$base/ancestor" "$base/ancestor/work"
expect_failure() {
	if "$@" > "$base/stdout" 2> "$base/stderr"; then
		printf '%s\n' 'FAIL: unexpected success' >&2; exit 1
	fi
}
(
	unset VERTRICE_CRUSH_PROFILE
	expect_failure "$launcher" attended "$base/work" "$name"
	grep -q 'set VERTRICE_CRUSH_PROFILE' "$base/stderr"
)
(
	for profile in '' relative "$base/missing"; do
		VERTRICE_CRUSH_PROFILE=$profile expect_failure "$launcher" attended "$base/work" "$name"
	done
)
[ ! -e "$state" ]
[ ! -e "$base/work/crush.json" ]
# Sibling physical names must not alias when pwd's delimiter is stripped.
nl='
'
mkdir "$base/work$nl"
expect_failure "$launcher" unattended "$base/work$nl" "$name" - < /dev/null
grep -q 'newline in workspace path' "$base/stderr"
[ ! -e "$state" ]
[ ! -e "$HOME/.local/state/vertrice/crush-work" ]
[ -z "$(ls -A "$base/work")" ]
[ -z "$(ls -A "$base/work$nl")" ]
printf '%s\n' 'PASS: trailing-newline sibling rejected before workspace/config/job changes' > "$base/newline.txt"
expect_failure "$launcher" unattended relative "$name" -
grep -q 'explicit absolute' "$base/stderr"
printf '{}\n' > "$base/work/.crush.json"
expect_failure "$launcher" unattended "$base/work" "$name" -
grep -q 'config collision' "$base/stderr"
rm "$base/work/.crush.json"
printf '{}\n' > "$base/ancestor/crushrc"
expect_failure "$launcher" research "$base/ancestor/work" "$name" -
grep -q 'config collision' "$base/stderr"
# Empty stdin creates the job/config but must never invoke Crush.
expect_failure "$launcher" unattended "$base/work" "$name" - < /dev/null
grep -q 'empty task' "$base/stderr"
[ ! -e "$state/data/crush.db" ]
[ ! -e "$state/lock" ]
cmp "$base/work/crush.json" "$HOME/.local/share/vertrice/crush/unattended.json"
expect_failure "$launcher" unattended "$base/work" "$name" -
grep -q 'config collision' "$base/stderr"
expect_failure "$launcher" research "$base/work" "$name" - --resume
grep -q 'mode differs' "$base/stderr"
printf '\n' >> "$base/work/crush.json"
expect_failure "$launcher" unattended "$base/work" "$name" - --resume
grep -q 'project config changed' "$base/stderr"
cp "$HOME/.local/share/vertrice/crush/unattended.json" "$base/work/crush.json"
mkdir "$state/lock"
expect_failure "$launcher" unattended "$base/work" "$name" - --resume
grep -q 'job already active' "$base/stderr"
rmdir "$state/lock"
[ ! -e "$state/data/crush.db" ]
[ ! -e "$base/crush-ran" ]
python3 "$assets/test-cancellation.py" "$base/cancellation" "$source"
# Disposable fixed-path substitutions only: never launch an owner xterm/Crush.
python3 - "$base/terminal" "$source" <<'PY'
import json
import os
from pathlib import Path
import subprocess
import sys

root = Path(sys.argv[1])
root.mkdir()
home = Path(os.environ['HOME'])
launcher = home / '.local/bin/vertrice-crush'
launcher.parent.mkdir(parents=True)
fake_xterm = root / 'fake-xterm'
fake_crush = root / 'fake-crush'
xlog = root / 'xterm.json'
clog = root / 'fake-crush-argv.json'
source = Path(sys.argv[2]).read_text()
for old, new in [('/usr/X11R6/bin/xterm', str(fake_xterm)),
                 ('/usr/local/bin/crush', str(fake_crush))]:
    assert source.count(old) == 1, old
    source = source.replace(old, new)
launcher.write_text(source)
launcher.chmod(0o700)
fake_xterm.write_text('#!' + sys.executable + '\n' +
    'import json, os, sys\n' +
    'with open(' + repr(str(xlog)) + ', "w") as f: json.dump(sys.argv[1:], f)\n' +
    'assert sys.argv[1] == "-e"\n' +
    'os.execv(sys.argv[2], sys.argv[2:])\n')
fake_crush.write_text('#!' + sys.executable + '\n' +
    'import json, os, sys\n' +
    'with open(' + repr(str(clog)) + ', "w") as f:\n' +
    '    json.dump({"argv": sys.argv[1:], "env": dict(os.environ)}, f)\n' +
    'sys.exit(23)\n')
for path in (fake_xterm, fake_crush):
    path.chmod(0o700)
# Quotes, whitespace and shell metacharacters must survive as one argv item.
work = root / "work space 'quote' ; $(not-a-command)"
work.mkdir()
job = home / '.local/state/vertrice/crush-work/terminal-test'
for extra in ([], ['--resume']):
    result = subprocess.run([str(launcher), 'terminal', str(work),
        'terminal-test', *extra], capture_output=True, timeout=15)
    assert result.returncode == 23, (result.returncode, result.stderr)
    assert json.loads(xlog.read_text()) == [
        '-e', str(launcher), 'attended', str(work), 'terminal-test', *extra]
    actual = json.loads(clog.read_text())
    assert actual['argv'] == ['--cwd', str(work), '--data-dir', str(job / 'data')] + (
        ['--continue'] if extra else [])
    assert actual['env']['HOME'] == os.environ['VERTRICE_CRUSH_PROFILE'] + '/home'
    assert actual['env']['CRUSH_GLOBAL_DATA'] == os.environ['VERTRICE_CRUSH_PROFILE'] + '/data/crush'
    assert actual['env']['VERTRICE_CRUSH_SHELL_LSP'] == str(home / '.local/bin/shell-lsp-oksh')
    assert actual['env']['CRUSH_CLIENT_SERVER'] == 'false'
    for key in ('TMPDIR', 'XDG_CONFIG_HOME', 'XDG_CACHE_HOME',
                'CRUSH_GLOBAL_CONFIG', 'CRUSH_CACHE_DIR', 'CRUSH_SKILLS_DIR'):
        assert Path(actual['env'][key]).is_relative_to(job), (key, actual['env'][key])
    assert (job / 'mode').read_text() == 'attended\n'
    assert (work / 'crush.json').read_bytes() == (
        home / '.local/share/vertrice/crush/attended.json').read_bytes()
    assert not (job / 'lock').exists()
# Bad terminal syntax must not start even the fake xterm.
xlog.unlink()
for args in ([], [str(work), 'terminal-test', '--bad'],
             [str(work), 'terminal-test', '--resume', 'extra']):
    result = subprocess.run([str(launcher), 'terminal', *args],
        capture_output=True, timeout=15)
    assert result.returncode == 2, result.stderr
    assert not xlog.exists()
# The terminal alias still reaches the existing physical-path protection.
newline_work = root / 'newline\n'
newline_work.mkdir()
clog.unlink()
result = subprocess.run([str(launcher), 'terminal', str(newline_work),
    'terminal-newline'], capture_output=True, timeout=15)
assert result.returncode == 1 and b'newline in workspace path' in result.stderr
assert not clog.exists()
assert not (newline_work / 'crush.json').exists()
assert not (job.parent / 'terminal-newline').exists()
(root / 'result.txt').write_text(
    'PASS: exact xterm argv; quoted workspace; attended fresh/resume forwarding; '
    'dedicated profile in place; exit status; bad syntax; newline rejection. '
    'Fake executables only, no real terminal/auth/model.\n')
print((root / 'result.txt').read_text(), end='')
PY
printf '%s\n' "PASS: newline, collision, empty-task, resume integrity, lock, cancellation and terminal checks; no inference. Job: $name"
