# sysact, the power menu (Super+BackSpace), on OpenBSD: what each entry
# runs. zzz and ZZZ go through apmd, which asks xidle to lock (config.sh).

sa_setup() {
	export WM=cwm
	for v in xlock ZZZ zzz xset pauseallmpv sb-refresh; do
		ln -s "$VT_MOCKS/_log" "$T/bin/$v"
	done
}
# sa_pick ENTRY: choose ENTRY in the menu.
sa_pick() { answers "$1"; "$VT_SH" "$REPO/.local/bin/sysact"; }
# sound: the sound and lock steps, in the order they ran.
sound() { grep -E '^(sndioctl|xlock|sb-refresh)' "$VT_STATE/log" | sed 's/ $//'; }

t_sysact_menu() {
	sa_setup
	sa_pick '🔒 lock'
	eq "the entries, \$WM named" "🔒 lock
🚪 leave cwm
♻️ renew cwm
🐻 hibernate
🔃 reboot
🖥️shutdown
💤 sleep
📺 display off" "$(cat "$VT_STATE/menu.1")"
	logged '^dmenu -i -p Action: $'
}

# Lock: music paused, sound muted while xlock holds the screen, then back
# on, but only if it was on before.
t_sysact_lock() {
	sa_setup
	sa_pick '🔒 lock' || fail "lock failed"
	waitfor 2 grep -q '^mpc pause$' "$VT_STATE/log" || fail "mpd not paused"
	waitfor 2 grep -q '^pauseallmpv' "$VT_STATE/log" || fail "mpv not paused"
	eq "muted while locked, then unmuted" "sndioctl -q output.mute=1
xlock
sndioctl -q output.mute=0
sb-refresh" "$(sound)"
	: >"$VT_STATE/log"; rm -f "$VT_STATE/dmenu.n"
	SND_MUTE=1 sa_pick '🔒 lock'
	eq "muted before: stays muted" "sndioctl -q output.mute=1
xlock
sb-refresh" "$(sound)"
}

t_sysact_power() {
	sa_setup
	for pair in '🐻 hibernate:^ZZZ $' '💤 sleep:^zzz $' \
	    '🚪 leave cwm:^pkill -TERM -xn cwm$' '♻️ renew cwm:^pkill -HUP -xn cwm$' \
	    '🔃 reboot:^xterm -e doas reboot$' '🖥️shutdown:^xterm -e doas shutdown -p now$' \
	    '📺 display off:^xset dpms force off$'; do
		: >"$VT_STATE/log"; rm -f "$VT_STATE/dmenu.n"
		sa_pick "${pair%%:*}"	# pkill's status is its own: no cwm runs here
		logged "${pair#*:}"
		eq "${pair%%:*}: one action" 2 "$(grep -c . "$VT_STATE/log")"	# dmenu's line and it
	done
}

t_sysact_cancel() {
	sa_setup
	answers
	"$VT_SH" "$REPO/.local/bin/sysact"; eq "Escape: exit 1" 1 "$?"
	eq "Escape: nothing run" "dmenu -i -p Action: " "$(cat "$VT_STATE/log")"
}
