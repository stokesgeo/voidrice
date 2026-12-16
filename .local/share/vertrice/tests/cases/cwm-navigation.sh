# Navigation bindings and real cwm behavior on an authenticated private X.
# CWM_NAV_CONFIG permits a pre-change config for baseline reproduction.

# Bound each input driver locally; the runner's SIGKILL watchdog cannot run
# the case's traps, so register drivers as well as all persistent fixtures.
cwm_nav_drive() {
	xdotool "$@" &
	dp=$!; track "$dp"
	i=0
	while kill -0 "$dp" 2>/dev/null; do
		i=$((i + 1))
		if [ "$i" -ge 20 ]; then
			kill -KILL "$dp" 2>/dev/null
			wait "$dp" 2>/dev/null
			fail "xdotool timed out: $*" >&2
		fi
		sleep .1
	done
	wait "$dp" || fail "xdotool failed: $*" >&2
}
t_cwm_navigation_bindings() {
	c=${CWM_NAV_CONFIG:-$REPO/.config/cwm/cwmrc}
	for spec in 'bind-key 4-u menu-window' 'bind-key 4-d menu-exec' \
	    'bind-key 4-space appsearch' 'bind-key 4-t window-vtile' \
	    'bind-key 4S-u window-maximize' 'bind-mouse 1 menu-window' \
	    'bind-mouse 2 menu-group' 'bind-mouse 3 menu-exec' \
	    'bind-mouse 4-1 window-move' 'bind-mouse 4-3 window-resize'; do
		set -- $spec
		eq "$1 $2" "$3" "$(awk -v kind="$1" -v key="$2" \
		    '$1 == kind && $2 == key { print $3 }' "$c")"
	done
}

cwm_nav_private_start() {
	[ "$VT_HOST" = OpenBSD ] || skip 'requires native OpenBSD cwm/Xvfb'
	# Bypass suite mocks, wrappers and the live DISPLAY. No live clients.
	PATH=/bin:/usr/bin:/usr/X11R6/bin:/usr/local/bin
	export PATH
	unset DISPLAY XAUTHORITY XENVIRONMENT XUSERFILESEARCHPATH
	for tool in Xvfb cwm xauth openssl xdpyinfo xdotool xterm xwininfo xprop; do
		command -v "$tool" >/dev/null || skip "missing $tool"
	done
	umask 077
	mkdir -p "$T/apps"
	cat >"$T/apps/vt-nav-app" <<'EOF'
#!/bin/sh
echo "$$" >>"$T/.pids"
printf 'executed\n' >>"$HOME/app-receipt"
EOF
	chmod +x "$T/apps/vt-nav-app"
	PATH=$T/apps:$PATH
	export PATH
	# Keep the actual config; only add a disposable hide binding.
	cp "${CWM_NAV_CONFIG:-$REPO/.config/cwm/cwmrc}" "$T/private.cwmrc"
	printf '\nbind-key 4-z window-hide\n' >>"$T/private.cwmrc"
	cwm -n -c "$T/private.cwmrc" || fail 'private config rejected'
	n=180
	while [ -e "/tmp/.X$n-lock" ] || [ -e "/tmp/.X11-unix/X$n" ]; do
		n=$((n + 1)); [ "$n" -lt 220 ] || skip 'no private display slot'
	done
	DISPLAY=:$n XAUTHORITY=$T/auth
	export DISPLAY XAUTHORITY
	touch "$XAUTHORITY"
	xauth -f "$XAUTHORITY" add "$DISPLAY" . "$(openssl rand -hex 16)" || fail 'xauth'
	xp= wp= ap=
	trap 'for p in "$ap" "$wp" "$xp"; do [ -z "$p" ] || kill "$p" 2>/dev/null; done; wait 2>/dev/null || :' EXIT
	trap 'exit 130' HUP INT TERM
	Xvfb "$DISPLAY" -screen 0 1024x768x24 -noreset -nolisten tcp -auth "$XAUTHORITY" >"$T/xvfb.log" 2>&1 & xp=$!; track "$xp"
	private_ready() {
		[ -f "/tmp/.X$n-lock" ] && read -r owner <"/tmp/.X$n-lock" &&
		    [ "$owner" = "$xp" ] && xdpyinfo >/dev/null 2>&1
	}
	waitfor 3 private_ready || fail 'owned Xvfb not ready'
	: >"$T/no-cookie"
	if XAUTHORITY=$T/no-cookie xdpyinfo >/dev/null 2>&1; then
		fail 'Xvfb accepted an unauthenticated client'
	fi
	echo 'PASS owned Xvfb with TCP disabled rejects clients without its cookie'
	cwm -c "$T/private.cwmrc" >"$T/cwm.log" 2>&1 & wp=$!; track "$wp"
	wm_ready() { xprop -root _NET_SUPPORTED | grep -q _CWM_WM_STATE_FREEZE; }
	waitfor 3 wm_ready || fail 'private cwm not ready'
	xterm -name vtNavHidden -title vtNavHidden -geometry 30x6+20+20 \
	    -e /bin/sh -c 'echo "$$" >>"$T/.pids"; exec /bin/sleep 60' \
	    >"$T/xterm.log" 2>&1 & ap=$!; track "$ap"
	cwm_nav_drive search --sync --onlyvisible --classname '^vtNavHidden$' >"$T/windows"
	read -r w <"$T/windows"
	[ -n "$w" ] || fail 'fixture client missing'
}

t_cwm_navigation_private_x() {
	cwm_nav_private_start
	# A fresh Xvfb starts with PointerRoot focus; enter the cwm client first.
	cwm_nav_drive mousemove --window "$w" 10 10
	cwm_nav_drive windowactivate "$w"
	focused=0
	for attempt in 1 2 3 4 5 6 7 8 9 10; do
		cwm_nav_drive getwindowfocus >"$T/focus"
		read -r focus <"$T/focus"
		if [ "$focus" = "$w" ]; then focused=1; break; fi
		sleep .1
	done
	[ "$focused" = 1 ] || fail 'fixture activation did not focus'
	cwm_nav_drive key --clearmodifiers super+z
	sleep .2
	xwininfo -id "$w" | grep -q 'Map State: IsUnMapped' || fail 'fixture not hidden'
	bad=0
	# Cancellation must leave the client hidden; selecting it must unhide/focus.
	cwm_nav_drive key --clearmodifiers super+u; sleep .2
	cwm_nav_drive key Escape; sleep .2
	xwininfo -id "$w" | grep -q 'Map State: IsUnMapped' || fail 'cancel unhid client'
	cwm_nav_drive key --clearmodifiers super+u; sleep .2
	cwm_nav_drive type vtNavHidden; cwm_nav_drive key Return; sleep .3
	cwm_nav_drive getwindowfocus >"$T/focus"
	read -r focus <"$T/focus"
	if xwininfo -id "$w" | grep -q 'Map State: IsViewable' &&
	    [ "$focus" = "$w" ]; then
		echo 'PASS Win+U cancellation and hidden-window recovery/focus'
	else
		echo 'FAIL Win+U hidden-window recovery/focus'; bad=1
	fi
	# Keep the pointer on empty root, not the synthetic client's window.
	# Cancel a prepared command first, then reopen and execute it.
	receipt_executed() { [ "$(cat "$HOME/app-receipt" 2>/dev/null)" = executed ]; }
	# cwm keeps a menu opened by a mouse button only while that button is
	# held (a release away from an entry closes it), so mouse3 is driven as a
	# user must: press, type, then Escape or Return, then release.
	open_menu() {
		if [ "$1" = mouse3 ]; then cwm_nav_drive mousedown 3
		else cwm_nav_drive key --clearmodifiers super+d; fi
		sleep .4
	}
	close_menu() { [ "$1" != mouse3 ] || cwm_nav_drive mouseup 3; }
	for trigger in mouse3 win-d; do
		cwm_nav_drive mousemove 700 400
		open_menu "$trigger"
		cwm_nav_drive type vt-nav-app
		cwm_nav_drive key Escape; sleep .2
		close_menu "$trigger"
		[ ! -e "$HOME/app-receipt" ] || fail "$trigger cancel executed app"
		open_menu "$trigger"
		cwm_nav_drive type vt-nav-app; cwm_nav_drive key Return
		waitfor 3 receipt_executed || :
		close_menu "$trigger"
		if receipt_executed; then
			echo "PASS $trigger cancellation and synthetic app execution"
		else
			echo "FAIL $trigger synthetic app execution"; bad=1
		fi
		rm -f "$HOME/app-receipt"
	done
	xprop -id "$w" WM_STATE
	xwininfo -id "$w" | grep 'Map State:'
	[ ! -s "$T/cwm.log" ] || fail 'cwm diagnostics (see cwm.log)'
	[ "$bad" = 0 ] || fail 'private cwm navigation regression'
}

# Give launch and legacy navigation separate runs under the same watchdog.
t_cwm_navigation_launcher_x() {
	cwm_nav_private_start
	[ -x /usr/local/bin/dmenu ] && command -v dmenu_path >/dev/null ||
	    skip 'missing dmenu or dmenu_path'
	# Exercise the deployed wrapper and reload path with harmless targets.
	cp "$REPO/.local/bin/openbsd/appsearch" "$T/apps/appsearch"
	ln -s "$REPO/.local/bin/openbsd/dmenu" "$T/apps/dmenu"
	cat >"$T/apps/sb-show" <<'EOF'
#!/bin/sh
printf 'action\n' >>"$HOME/app-receipt"
EOF
	chmod +x "$T/apps/appsearch" "$T/apps/sb-show"
	# stest complains about a missing cache on the first dmenu_path run.
	mkdir -p "$XDG_CACHE_HOME"
	touch -t 200001010000 "$XDG_CACHE_HOME/dmenu_run"
	kill -HUP "$wp" || fail 'private cwm reload'
	sleep .5
	xwininfo -id "$w" | grep -q 'Map State: IsViewable' || fail 'reload lost fixture client'
	search_pick() {
		cwm_nav_drive key --clearmodifiers super+space
		sleep .4
		cwm_nav_drive type "$1"; cwm_nav_drive key "$2"
		sleep .3
	}
	search_pick vt-nav-app Escape
	[ ! -e "$HOME/app-receipt" ] || fail 'app search Escape executed app'
	search_pick 'vt-nav-app; vt-nav-app' Return
	[ ! -e "$HOME/app-receipt" ] || fail 'app search executed typed shell text'
	# The picks before this one, had they run late, would show here too: one
	# line is this pick alone.
	search_pick vt-nav-app Return
	waitfor 3 test -s "$HOME/app-receipt" || fail 'app search did not run the executable'
	eq 'app search ran one executable, and nothing before it' executed "$(cat "$HOME/app-receipt")"
	rm -f "$HOME/app-receipt"
	search_pick 'system status' Return
	waitfor 3 test -s "$HOME/app-receipt" || fail 'app search did not run the system action'
	eq 'app search ran one system action' action "$(cat "$HOME/app-receipt")"
	[ ! -s "$T/cwm.log" ] || fail 'cwm diagnostics (see cwm.log)'
	echo 'PASS Win+Space app/action selection, cancellation and non-shell input'
}

# The first-master tiling helper (.local/src/cwm-autotile), built with
# warnings as errors and run under the real .xsession on its own Xvfb.
t_cwm_autotile() {
	[ "$VT_HOST" = OpenBSD ] || skip 'requires native OpenBSD cwm/Xvfb'
	PATH=/bin:/usr/bin:/usr/X11R6/bin:/usr/local/bin
	export PATH
	unset DISPLAY XAUTHORITY
	for tool in cc make Xvfb xauth openssl xdpyinfo cwm xprop xwininfo xdotool xrandr; do
		command -v "$tool" >/dev/null 2>&1 || skip "needs $tool"
	done
	/bin/ksh "$REPO/.local/share/vertrice/tests/cwm-autotile/x-test.sh" >"$T/out" 2>&1 ||
		fail "$(tail -30 "$T/out")"
}

# The session starts cwm-autotile from where `make` leaves it: the source
# folder, named by the Makefile's PROG, like sd's proc-cwd and crush's box.
t_cwm_autotile_path() {
	src=$REPO/.local/src/cwm-autotile
	prog=$(awk '$1 == "PROG=" { print $2 }' "$src/Makefile")
	eq 'Makefile builds' cwm-autotile "$prog"
	grep -q '^	src=$HOME/.local/src/cwm-autotile autotile=$src/cwm-autotile$' \
	    "$REPO/.config/x11/xinitrc" || fail 'xinitrc does not start the built cwm-autotile'
	grep -q '(cd -- "$src" && make)' "$REPO/.config/x11/xinitrc" ||
		fail 'xinitrc does not build cwm-autotile'
}
