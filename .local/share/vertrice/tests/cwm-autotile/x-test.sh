#!/bin/sh
# cwm-autotile on its own Xvfb with the real cwmrc and .xsession. Run with
# /bin/ksh on OpenBSD (t_cwm_autotile). Every X command uses that server.
set -eu
PATH=/bin:/usr/bin:/usr/X11R6/bin:/usr/local/bin
export PATH
umask 077
src=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)
repo=$(CDPATH='' cd -- "$src/../../../../.." && pwd -P)
prod=$repo/.local/src/cwm-autotile
config=$repo/.config/cwm/cwmrc
for tool in cc make Xvfb xauth openssl xdpyinfo cwm xprop xwininfo xdotool xrandr ssh-agent pgrep pkill; do
	command -v "$tool" >/dev/null || { echo "missing $tool" >&2; exit 1; }
done
T=$(mktemp -d /tmp/cwm-autotile.XXXXXXXX)
pids=
cleanup() {
	if [ -n "${sessionpid:-}" ]; then
		pkill -KILL -P "$sessionpid" -x 'cwm|sleep|sh' 2>/dev/null || :
		pkill -KILL -xf "$helper --wait-for-cwm" 2>/dev/null || :
	fi
	for pid in $pids; do kill "$pid" 2>/dev/null || :; done
	wait 2>/dev/null || :
	rm -rf -- "$T"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
fail() {
	echo "FAIL: $*" >&2
	if [ -n "${sessionpid:-}" ]; then
		ps -ax -o pid,ppid,stat,wchan,comm | awk -v s="$sessionpid" \
		    'NR == 1 || $1 == s || $2 == s' >&2
	fi
	for log in "$T/watcher.log" "$T/cwm.log" "$T/xvfb.log"; do
		[ ! -s "$log" ] || tail -20 "$log" >&2
	done
	exit 1
}
track() { pids="$1 $pids"; }
stop_child() {
	kill "$1" || fail "could not stop $1"
	wait "$1" 2>/dev/null || :
	forget_child "$1"
}
forget_child() {
	remaining=
	for pid in $pids; do
		[ "$pid" = "$1" ] || remaining="$remaining $pid"
	done
	pids=$remaining
}
until_ok() {
	i=0
	until "$@"; do
		i=$((i + 1))
		[ "$i" -lt 40 ] || return 1
		sleep .1
	done
}

export HOME="$T" XDG_CONFIG_HOME="$T" XDG_CACHE_HOME="$T" XDG_STATE_HOME="$T/state" TMPDIR="$T"
unset XENVIRONMENT XUSERFILESEARCHPATH
cp "$prod/Makefile" "$prod/cwm-autotile.c" "$T/"
(cd "$T" && make CFLAGS='-O2 -Wall -Wextra -Werror')
cc -Wall -Wextra -Werror -I/usr/X11R6/include -L/usr/X11R6/lib \
    -o "$T/client" "$src/x-client.c" -lX11
cc -Wall -Wextra -Werror -I"$prod" -I/usr/X11R6/include -L/usr/X11R6/lib \
    -o "$T/plan" "$src/x-plan.c" -lXrandr -lX11-xcb -lX11 -lxcb-randr -lxcb
cwm -n -c "$config"
n=180
while [ -e "/tmp/.X$n-lock" ] || [ -e "/tmp/.X11-unix/X$n" ]; do
	n=$((n + 1))
	[ "$n" -lt 220 ] || fail 'no free display'
done
export DISPLAY=":$n" XAUTHORITY="$T/auth"
: >"$XAUTHORITY"
xauth add "$DISPLAY" . "$(openssl rand -hex 16)"
Xvfb "$DISPLAY" -screen 0 1024x768x24 -noreset -nolisten tcp \
    -auth "$XAUTHORITY" >"$T/xvfb.log" 2>&1 &
xp=$!; track "$xp"
xvfb_ready() {
	[ -f "/tmp/.X$n-lock" ] && read -r owner <"/tmp/.X$n-lock" &&
	    [ "$owner" = "$xp" ] && xdpyinfo >/dev/null 2>&1
}
until_ok xvfb_ready || fail 'owned Xvfb not ready'
: >"$T/no-cookie"
if XAUTHORITY=$T/no-cookie xdpyinfo >/dev/null 2>&1; then
	fail 'Xvfb accepted an unauthenticated client'
fi
echo 'PASS owned Xvfb with TCP disabled rejects clients without its cookie'
for invalid in root none wm; do
	if "$T/plan" "$invalid" >"$T/watcher.log" 2>&1; then
		fail "accepted $invalid in client list"
	else
		[ "$?" -eq 1 ] || fail "unexpected exit for $invalid in client list"
	fi
	grep -q 'invalid window ID in cwm client list' "$T/watcher.log" ||
	    fail "missing diagnostic for $invalid in client list"
done
for transform in scaled unreadable; do
	if "$T/plan" "$transform" >"$T/watcher.log" 2>&1; then
		fail "accepted $transform active RandR transform"
	else
		[ "$?" -eq 1 ] || fail "unexpected exit for $transform transform"
	fi
	case $transform in
	scaled) diagnostic='requires an identity active RandR transform' ;;
	unreadable) diagnostic='cannot read active RandR transform' ;;
	esac
	grep -q "$diagnostic" "$T/watcher.log" || fail "missing diagnostic for $transform transform"
done
"$T/plan" || fail 'near-send fixture'
echo 'PASS impossible IDs; queued group and freeze/thaw plus resampled freeze (zero ConfigureRequests); size-hint retry without hint-only reflow'
echo 'PASS Xvfb identity; near-send reply fixtures reject scaled active and unreadable transforms, allow pending-only scaling'
# Test the real .xsession entrypoint, isolating the unrelated profile, bar
# and D-Bus jobs. Start without an SSH agent unless explicitly requested.
mkdir -p "$T/cwm" "$T/x11" "$T/bin" "$T/.local/src/cwm-autotile"
cp "$config" "$T/cwm/cwmrc"
: >"$T/x11/xprofile"
for stub in xterm dbus-launch; do
	printf '#!/bin/sh\nexit 0\n' >"$T/bin/$stub"
	chmod +x "$T/bin/$stub"
done
# The session builds the helper from its source on first use.
helper=$T/.local/src/cwm-autotile/cwm-autotile
cp "$prod/Makefile" "$prod/cwm-autotile.c" "${helper%/*}/"
export PATH="$T/bin:$PATH" WM=cwm TERMINAL=xterm
unset SSH_AUTH_SOCK SSH_AGENT_PID
session_start() {
	/bin/sh "$repo/.xsession" >"$T/cwm.log" 2>&1 & sessionpid=$!; track "$sessionpid"
}
wm_ready() {
	cwmpid=$(pgrep -P "$sessionpid" -x cwm) &&
	check=$(xprop -root _NET_SUPPORTING_WM_CHECK | awk '/window id/ {print $NF}') &&
	    [ -n "$check" ] &&
	    xprop -id "$check" _NET_SUPPORTING_WM_CHECK 2>/dev/null | grep -q "window id # $check$" &&
	    xprop -root _NET_SUPPORTED | grep -q _CWM_WM_STATE_FREEZE
}
watching() { grep -q 'watching cwm' "$1"; }
# The session's watcher runs under its restart loop, a child of the session.
watcher_pid() { pgrep -xf "$helper --wait-for-cwm"; }
start_ready() {
	session_start
	until_ok wm_ready || fail 'xsession cwm not ready'
}
exited() { ! kill -0 "$1" 2>/dev/null; }
session_start
# The session builds the helper (base make, default flags) before cwm starts.
i=0
until [ -x "$helper" ]; do
	i=$((i + 1))
	[ "$i" -lt 600 ] || fail 'xsession did not build cwm-autotile'
	sleep .1
done
until_ok wm_ready || fail 'xsession cwm not ready'
[ ! -e "$XDG_STATE_HOME/vertrice/notices/cwm-autotile" ] || fail 'notice after a good build'
until_ok watching "$T/cwm.log" || fail 'xsession autotiler not ready'
wp=$(watcher_pid) || fail 'xsession did not start the autotiler'
if "$T/cwm-autotile" >"$T/watcher.log" 2>&1; then
	fail 'duplicate watcher was accepted'
fi
grep -q 'already running' "$T/watcher.log" || fail 'missing duplicate diagnostic'
[ "$(watcher_pid)" = "$wp" ] || fail 'duplicate disturbed session watcher'
echo 'PASS real .xsession starts cwm through ssh-agent and owns one watcher; duplicate refused'

viewable() { xwininfo -id "$1" 2>/dev/null | grep -q 'Map State: IsViewable'; }
make_client() {
	name=$1
	"$T/client" "$@" >"$T/$name.id" & cp=$!; track "$cp"
	until_ok test -s "$T/$name.id" || fail "missing $name ID"
	read -r id <"$T/$name.id"
	until_ok viewable "$id" || fail "$name not viewable"
}
geometry() {
	xwininfo -id "$1" | awk '
	    /Absolute upper-left X:/ { x=$NF }
	    /Absolute upper-left Y:/ { y=$NF }
	    /Width:/ { w=$NF } /Height:/ { h=$NF }
	    /Border width:/ { print x,y,w,h,$NF }'
}
matches() { [ "$(geometry "$1")" = "$2" ]; }
expect() { until_ok matches "$1" "$2" || fail "$1: expected '$2', got '$(geometry "$1")'"; }
size() { geometry "$1" | awk '{ print $3,$4,$5 }'; }
solo='0 0 1010 732 7'
left='0 0 549 732 7'
right='563 0 447 732 7'
upper='563 0 447 359 7'
lower='563 373 447 359 7'
make_client first; first=$id; fp=$cp
expect "$first" "$solo"
if xprop -id "$first" _NET_WM_STATE | grep -Eq 'MAXIMIZED|FULLSCREEN'; then
	fail 'solo layout set a maximize or fullscreen state'
fi
make_client second; second=$id; sp=$cp
expect "$first" "$left"; expect "$second" "$right"
make_client third; third=$id
expect "$first" "$left"; expect "$second" "$upper"; expect "$third" "$lower"
echo 'PASS exact solo, 55% master and two right stack slots (gap and borders preserved)'

make_client vbar; bar=$id
excluded=
for name in spterm spcalc spclaude; do
	make_client "$name"; excluded="$excluded $id"
	xprop -id "$id" _NET_WM_DESKTOP | grep -q '4294967295' || fail "$name not sticky"
done
make_client transient "$first"; excluded="$excluded $id"
xprop -id "$id" WM_TRANSIENT_FOR | grep -q "$first" || fail 'not an ICCCM transient'
for name in dialog utility; do
	make_client "$name"; excluded="$excluded $id"
done
# The fourth eligible client must be reconciled with all exclusions present.
make_client barrier; barrier=$id; bp=$cp
expect "$barrier" '563 497 447 235 7'
expect "$first" "$left"; expect "$second" '563 0 447 234 7'
expect "$third" '563 248 447 235 7'
matches "$bar" '100 746 220 22 0' || fail "vbar geometry: $(geometry "$bar")"
for excluded_id in $excluded; do
	matches "$excluded_id" '100 100 220 90 7' ||
	    fail "excluded $excluded_id geometry: $(geometry "$excluded_id")"
done
stop_child "$bp"
expect "$second" "$upper"; expect "$third" "$lower"
echo 'PASS full geometry of vbar, sticky scratch clients, transient, dialog and utility after reconciliation'

# A manually displaced tile makes any unintended focus-triggered reflow visible.
xdotool windowmove --sync "$first" 30 30
moved=$(geometry "$first")
[ "$moved" != "$left" ] || fail 'focus sentinel was not moved'
focused() { [ "$(xdotool getwindowfocus 2>/dev/null)" = "$(( $1 ))" ]; }
xdotool mousemove 950 680; until_ok focused "$third" || fail 'third did not focus'
xdotool mousemove 500 680; until_ok focused "$first" || fail 'first did not focus'
sleep .3
matches "$first" "$moved" || fail 'focus reflowed layout'
echo 'PASS real pointer focus changes do not reflow moved tile'

xdotool key --clearmodifiers super+2
hidden() { xwininfo -id "$1" | grep -q 'Map State: IsUnMapped'; }
until_ok hidden "$first" || fail 'group 1 still visible'
make_client group2; g2=$id
expect "$g2" "$solo"
xdotool key --clearmodifiers super+ctrl+1
until_ok viewable "$first" || fail 'group 1 did not become visible again'
viewable "$g2" || fail 'fixture did not enter mixed visibility'
make_client mixed; mixed=$id; mp=$cp
sleep .3
[ "$(size "$mixed")" = '220 90 7' ] || fail 'tiled with two groups visible'
matches "$first" "$moved" || fail 'reflowed with two groups visible'
matches "$g2" "$solo" || fail 'changed the other visible group'
stop_child "$mp"
xdotool key --clearmodifiers super+1
until_ok hidden "$g2" || fail 'group 2 still visible'
expect "$first" "$left"; expect "$second" "$upper"; expect "$third" "$lower"
echo 'PASS one-group switching preserves age; mixed visible groups pause moves'

stop_child "$fp"
expect "$second" "$left"; expect "$third" "$right"
stop_child "$sp"
expect "$third" "$solo"
echo 'PASS closing master promotes oldest survivor; last survivor expands'

xdotool mousemove 900 670; until_ok focused "$third" || fail 'solo tile did not focus'
is_full() { xprop -id "$third" _NET_WM_STATE | grep -q _NET_WM_STATE_FULLSCREEN; }
xdotool key --clearmodifiers super+f
until_ok is_full || fail 'cwm fullscreen did not take effect'
full=$(geometry "$third")
make_client whilefull; other=$id; op=$cp
sleep .3
is_full && matches "$third" "$full" && [ "$(size "$other")" = '220 90 7' ] ||
    fail 'autotiler interfered with fullscreen'
stop_child "$op"
xdotool mousemove 900 670; until_ok focused "$third" || fail 'fullscreen tile did not focus'
xdotool key --clearmodifiers super+f
expect "$third" "$solo"
echo 'PASS cwm fullscreen and its geometry are left alone'

# A positive reflow immediately before SIGINT rules out an earlier failure.
make_client prestop; pre=$id; pp=$cp
expect "$third" "$left"; expect "$pre" "$right"
stop_child "$pp"
expect "$third" "$solo"
xdotool windowmove --sync "$third" 30 30
stopped_geometry=$(geometry "$third")
[ "$stopped_geometry" != "$solo" ] || fail 'stop sentinel was not moved'
kill -INT "$wp" || fail 'could not send SIGINT to session watcher'
until_ok exited "$wp" || fail 'session watcher did not stop on SIGINT'
make_client after; after=$id; ap=$cp
matches "$after" '100 100 220 90 7' || fail "new window geometry after stop: $(geometry "$after")"
matches "$third" "$stopped_geometry" || fail 'existing geometry changed on stop'
echo 'PASS SIGINT stops the session watcher; new and existing geometry unchanged'

stop_child "$ap"
: >"$T/watcher.log"
"$T/cwm-autotile" >"$T/watcher.log" 2>&1 & wp=$!; track "$wp"
until_ok watching "$T/watcher.log" || fail 'could not restart autotiler after SIGINT'
"$T/cwm-autotile" --stop
until_ok exited "$wp" || fail '--stop did not stop foreground-mode watcher'
wait "$wp" || fail '--stop did not exit successfully'
forget_child "$wp"
echo 'PASS same-display --stop ends the watcher without stopping cwm'

: >"$T/watcher.log"
"$T/cwm-autotile" >"$T/watcher.log" 2>&1 & wp=$!; track "$wp"
until_ok watching "$T/watcher.log" || fail 'could not restart autotiler for topology test'
expect "$third" "$solo"
xrandr --setmonitor narrow 512/135x768/203+0+0 screen >"$T/randr.log" 2>&1
xrandr --listactivemonitors | grep -q 'narrow 512/' || fail 'topology fixture did not change'
# Some monitor-object changes do not emit a usable notification. Even in
# that case the next proposed layout must check topology before moving.
make_client narrow
reject_topology() {
	until_ok exited "$1" || fail 'watcher did not reject changed topology'
	if wait "$1"; then fail 'watcher exited without reporting a refusal'; fi
	forget_child "$1"
	grep -Eq 'display changed|requires one active RandR monitor' "$T/watcher.log" ||
	    fail 'missing topology diagnostic'
}
reject_topology "$wp"
matches "$id" '100 100 220 90 7' || fail 'window moved or resized after topology change'
matches "$third" "$solo" || fail 'existing tile moved after topology change'
echo "PASS monitor-only change: $(tail -1 "$T/watcher.log")"
"$T/cwm-autotile" >"$T/watcher.log" 2>&1 & wp=$!; track "$wp"
reject_topology "$wp"
echo 'PASS startup refuses a monitor that does not cover the root'
xrandr --delmonitor narrow

cwm_idle() { ps -o wchan= -p "$cwmpid" | grep -q '^kqread[[:space:]]*$'; }
wait_cwm_idle() { until_ok cwm_idle || fail 'cwm did not block in its X event loop'; }
finish_session() {
	until_ok exited "$sessionpid" || fail 'xsession did not finish'
	wait "$sessionpid" || :
	forget_child "$sessionpid"
	sessionpid=
}
wait_cwm_idle
kill -TERM "$cwmpid"
finish_session

# HUP keeps cwm's PID; the login-owned watcher exits on X identity loss and
# the session starts a new one, as dwm keeps tiling after a restart.
start_ready
until_ok watching "$T/cwm.log" || fail 'no session watcher for re-exec'
wp=$(watcher_pid) || fail 'missing session watcher for re-exec'
old_cwmpid=$cwmpid
wait_cwm_idle
kill -HUP "$cwmpid"
until_ok exited "$wp" || fail 'watcher survived cwm re-exec'
grep -Eq 'window manager (exited|changed)' "$T/cwm.log" || fail 'missing re-exec diagnostic'
until_ok wm_ready || fail 'cwm did not return after re-exec'
[ "$cwmpid" = "$old_cwmpid" ] || fail 'fixture did not re-exec in place'
rewatching() { [ "$(grep -c 'watching cwm' "$T/cwm.log")" -ge 2 ]; }
until_ok rewatching || fail 'xsession did not restart the watcher after re-exec'
new_wp=$(watcher_pid) || fail 'missing restarted watcher'
[ "$new_wp" != "$wp" ] || fail 'watcher was not replaced'
make_client rewatched; rp=$cp
tiled() { [ "$(size "$1")" != '220 90 7' ]; }
until_ok tiled "$id" || fail 'restarted watcher did not tile a new window'
stop_child "$rp"
echo 'PASS idle cwm HUP re-execs in the same PID; the session restarts the watcher and tiling resumes'

# --stop is a deliberate stop: the session must not start the watcher again.
"$T/cwm-autotile" --stop
until_ok exited "$new_wp" || fail '--stop did not stop the session watcher'
sleep 3
if watcher_pid >/dev/null; then fail 'xsession restarted a watcher stopped with --stop'; fi
wait_cwm_idle
kill -TERM "$sessionpid"
finish_session
exited "$cwmpid" || fail 'session TERM left cwm running after watcher exited'
echo 'PASS --stop keeps the session watcher stopped; one session TERM stops idle cwm without an X wake'

# Active children must both go away when cwm exits, or when the session is
# asked to terminate. Test the direct cwm arm (preexisting SSH_AUTH_SOCK) too.
for target in cwm session; do
	if [ "$target" = session ]; then export SSH_AUTH_SOCK="$T/unused-agent"; fi
	start_ready
	until_ok watching "$T/cwm.log" || fail 'no watcher for cleanup test'
	wp=$(watcher_pid) || fail 'missing session watcher for cleanup'
	wait_cwm_idle
	if [ "$target" = cwm ]; then kill -TERM "$cwmpid"; else kill -TERM "$sessionpid"; fi
	finish_session
	if ! exited "$wp" || ! exited "$cwmpid"; then fail "$target shutdown left children"; fi
	echo "PASS $target TERM leaves neither cwm nor its watcher running"
done

# Deterministically cover the lost-wakeup case: cwm never exits on TERM.
printf '#!/bin/sh\ntrap "" TERM\nexec sleep 30\n' >"$T/bin/cwm"
chmod +x "$T/bin/cwm"
stubborn_cwm_pid() { pgrep -P "$sessionpid" -x sleep; }
session_start
until_ok stubborn_cwm_pid >/dev/null || fail 'TERM-ignoring cwm substitute did not start'
cwmpid=$(stubborn_cwm_pid)
kill -TERM "$sessionpid"
finish_session
exited "$cwmpid" || fail 'xsession left its TERM-ignoring cwm job running'
rm "$T/bin/cwm"
echo 'PASS one session TERM reaps a cwm job that ignores TERM, without an X wake'

# Use the same cwm config; exercise the actual XDG fallback for the opt-out.
for mode in unbuildable failed opt-out; do
	case $mode in
	unbuildable) rm "$helper" "$helper.c" ;;
	failed) printf '#!%s/no-such-interpreter\n' "$T" >"$helper"; chmod +x "$helper" ;;
	opt-out)
		cp "$T/cwm-autotile" "$helper"
		unset XDG_CONFIG_HOME
		: >"$HOME/.profile"
		mkdir -p "$HOME/.config/cwm" "$HOME/.config/x11"
		mv "$T/cwm/cwmrc" "$HOME/.config/cwm/cwmrc"
		mv "$T/x11/xprofile" "$HOME/.config/x11/xprofile"
		touch "$HOME/.config/cwm/autotile.off"
		;;
	esac
	start_ready
	case $mode in
	unbuildable)
		until_ok grep -q 'skipping cwm-autotile (cannot build it in' "$T/cwm.log" || fail 'missing build diagnostic'
		[ -s "$XDG_STATE_HOME/vertrice/notices/cwm-autotile" ] || fail 'missing build notice'
		;;
	failed) until_ok grep -Eq 'cwm-autotile: (not found|No such file or directory)' "$T/cwm.log" || fail 'missing exec failure diagnostic' ;;
	opt-out)
		# The real cwmrc sets a 22-pixel bottom gap; default cwm has none.
		xprop -root _NET_WORKAREA | grep -q '= 0, 0, 1024, 746' ||
		    fail 'cwm did not load the fallback cwmrc'
		;;
	esac
	make_client "$mode"; testpid=$cp
	sleep .3
	[ "$(size "$id")" = '220 90 7' ] || fail "$mode: geometry was tiled"
	if watcher_pid || watching "$T/cwm.log"; then fail "$mode: watcher was started"; fi
	stop_child "$testpid"
	wait_cwm_idle
	kill -TERM "$cwmpid"
	finish_session
	if [ "$mode" = opt-out ]; then
		echo 'PASS unset XDG_CONFIG_HOME: real xsession reads both ~/.config cwmrc and opt-out; cwm stays floating'
	else
		echo "PASS $mode: real xsession still runs floating cwm without a watcher"
	fi
done
