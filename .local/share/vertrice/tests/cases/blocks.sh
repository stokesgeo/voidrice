# Status blocks: each runs against the mocks and must print exactly what
# the bar should show. Mock defaults are an X220 on battery at 87%.

t_sb_battery() {
	eq "discharging" "🔋87%" "$(sb-battery)"
	eq "discharging and low" "🔋❗20%" "$(APM_L=20 sb-battery)"
	eq "charging" "🔌55%" "$(APM_L=55 APM_B=3 sb-battery)"
	eq "on AC, full" "⚡100%" "$(APM_L=100 APM_A=1 sb-battery)"
	eq "on AC, not charging" "🛑80%" "$(APM_L=80 APM_A=1 sb-battery)"
	eq "AC state unknown" "♻️87%" "$(APM_A=255 sb-battery)"
	out=$(APM_B=4 sb-battery); rc=$?
	eq "no battery: exit 1" 1 "$rc"
	eq "no battery: no output" "" "$out"
}

# On battery the bar shows the draw, from acpibat(4)'s rate sensor.
t_sb_battery_draw() {
	setsysctl hw.sensors.acpibat0.power0 "10.62 W (rate)"
	eq "discharging: the draw" "🔋87% 10.6W" "$(sb-battery)"
	eq "low: the draw too" "🔋❗20% 10.6W" "$(APM_L=20 sb-battery)"
	eq "charging: no draw" "🔌55%" "$(APM_L=55 APM_B=3 sb-battery)"
	eq "on AC: no draw" "🛑80%" "$(APM_L=80 APM_A=1 sb-battery)"
	setsysctl hw.sensors.acpibat0.power0 "0.00 W (rate)"
	eq "rate not read yet: no draw" "🔋87%" "$(sb-battery)"
	setsysctl hw.sensors.acpibat0.power0 "<missing>"
	eq "no sensor: no draw" "🔋87%" "$(sb-battery)"
}

# The scroll wheel sets the backlight, and the help says so.
t_sb_battery_clicks() {
	BLOCK_BUTTON=4 sb-battery >/dev/null
	logged '^xbacklight -set 80 -time 0$'
	BLOCK_BUTTON=5 sb-battery >/dev/null
	logged '^xbacklight -set 70 -time 0$'
	BLOCK_BUTTON=3 sb-battery >/dev/null
	logged '^- Scroll on the bar changes it\.$'
}

t_sb_brightness() {
	eq "level" "💡70%" "$(sb-brightness)"
	eq "fraction dropped" "💡5%" "$(VT_BACKLIGHT_LEVEL=5.49 sb-brightness)"
	VT_BACKLIGHT_FAIL=1 sb-brightness >/dev/null 2>&1
	eq "backend failure: exit 1" 1 "$?"
	"$VT_SH" "$REPO/.local/share/vertrice/tests/brightness.sh" || fail 'standalone brightness boundaries'
}

t_sb_cpu() {
	eq "cpu0 sensor" "🌡 52°C" "$(sb-cpu)"
	setsysctl hw.sensors.cpu0.temp0 "<missing>"
	eq "falls back to acpitz0" "🌡 50°C" "$(sb-cpu)"
	setsysctl hw.sensors.acpitz0.temp0 "<missing>"
	sb-cpu >/dev/null 2>&1
	eq "no sensor: exit 1" 1 "$?"
	echo 0 >"$VT_STATE/rc.sysctl-missing"
	out=$(sb-cpu 2>/dev/null); rc=$?
	eq "no sensor, sysctl exits 0: exit 1" 1 "$rc"
	eq "no sensor, sysctl exits 0: no output" "" "$out"
}

t_sb_cpubars() {
	eq "first run: idle bar per index" "🪨▁▁▁▁" "$(sb-cpubars)"
	[ -f "$XDG_CACHE_HOME/cpubarscache" ] || fail "no cache written"
	# cpu0: 100 ticks, 50 idle: half load. cpu2: 100 ticks, none idle.
	# cpu1 and cpu3 are offline SMT threads: their counters do not move.
	setsysctl kern.cp_time2.0 1050,0,500,0,100,10050
	setsysctl kern.cp_time2.2 3100,0,1000,0,200,5000
	eq "moving cores keep their positions" "🪨▅▁█▁" "$(sb-cpubars)"
	eq "no movement since: idle bars" "🪨▁▁▁▁" "$(sb-cpubars)"
}

t_sb_internet() {
	eq "wifi 71%, no cable, wg up" "📶 71% ❎ 🔒" "$(sb-internet)"
	fx ifconfig <<'EOF'
em0: flags=8843<UP,BROADCAST,RUNNING,SIMPLEX,MULTICAST> mtu 1500
	lladdr f0:de:f1:00:00:01
	media: Ethernet autoselect (1000baseT full-duplex)
	status: active
iwn0: flags=8802<BROADCAST,SIMPLEX,MULTICAST> mtu 1500
	groups: wlan
	media: IEEE802.11 autoselect
	status: no network
	ieee80211: nwid ""
EOF
	eq "wifi down, cable in" "❌ 🌐" "$(sb-internet)"
	fx ifconfig <<'EOF'
em0: flags=8802<BROADCAST,SIMPLEX,MULTICAST> mtu 1500
	media: Ethernet autoselect (none)
	status: no carrier
iwn0: flags=a48843<UP,BROADCAST,RUNNING,SIMPLEX,MULTICAST> mtu 1500
	groups: wlan
	media: IEEE802.11 autoselect
	status: no network
	ieee80211: nwid ""
tun0: flags=8010<POINTOPOINT,MULTICAST> mtu 1500
EOF
	eq "wifi up, not joined; tun down is no VPN" "📡 ❎" "$(sb-internet)"
	fx ifconfig <<'EOF'
lo0: flags=2008049<UP,LOOPBACK,RUNNING,MULTICAST,LRO> mtu 32768
em0: flags=8802<BROADCAST,SIMPLEX,MULTICAST> mtu 1500
	media: Ethernet autoselect (none)
	status: no carrier
EOF
	eq "no wifi card" "❎" "$(sb-internet)"
}

# Exact vmstat -s counters, deliberately unlike active/managed pages.
# Case-local links reuse the generic mock without reading host RAM or swap.
memory_fixture() {
	ln -s "$VT_MOCKS/_log" "$T/bin/vmstat"
	ln -s "$VT_MOCKS/_log" "$T/bin/swapctl"
	setsysctl hw.physmem 8589934592
	fx out.vmstat <<'EOF'
       4096 bytes per page
    2000000 pages managed
     524288 pages free
     100000 pages active
     200000 pages inactive
      12345 pages wired
EOF
	printf '%s\n' 'total: 12582912 512-blocks allocated, 4194304 used, 8388608 available' | fx out.swapctl
}

t_sb_memory() {
	memory_fixture
	eq "physical minus free, not active or managed" "🧠6.00GiB/8.00GiB 🐌 2.00/6.00GiB" "$(sb-memory)"
	logged '^vmstat -s$'
	logged '^swapctl -s$'
	printf '8192 bytes per page\n262144 pages free\n' | fx out.vmstat
	eq "native page size" "🧠6.00GiB/8.00GiB 🐌 2.00/6.00GiB" "$(sb-memory)"
	printf '4096 bytes per page\n0 pages free\n' | fx out.vmstat
	eq "zero free" "🧠8.00GiB/8.00GiB 🐌 2.00/6.00GiB" "$(sb-memory)"
	"$VT_SH" "$REPO/.local/share/vertrice/tests/sb-memory.sh" || fail "standalone memory accounting regression"
}

# The hogs on a click: ps's %mem and comm, summed per program, the
# biggest first. hogs_ps writes a ps that answers from $VT_STATE/procs.mem
# ("MEM<tab>COMM" lines) in the order the -o options ask.
hogs_ps() {
	cat >"$T/bin/ps" <<'EOF'
#!/bin/sh
case $* in
*'%mem= -o comm='*) tr '\t' ' ' <"$VT_STATE/procs.mem" ;;
*'comm= -o %mem='*) awk -F '\t' '{ print $2, $1 }' "$VT_STATE/procs.mem" ;;
*) exec "$VT_REAL_PS" "$@" ;;
esac
EOF
	chmod +x "$T/bin/ps"
}
t_sb_memory_hogs() {
	memory_fixture
	hogs_ps
	printf '1.5\tfirefox\n2\tfirefox\n0.5\txterm\n' | fx procs.mem
	BLOCK_BUTTON=1 sb-memory >/dev/null
	logged '^notify-send 🧠 Memory hogs 3.5 firefox$'
	logged '^0.5 xterm$'
}

# Per second since the last run: sbar runs it every 5 seconds or so.
t_sb_nettraf() {
	export VT_EPOCH=1000
	eq "first run: nothing to compare" "🔻   0B 🔺   0B" "$(sb-nettraf)"
	eq "cache holds the totals, loopback left out, and the time" "1000000 20000 1000" "$(cat "$XDG_CACHE_HOME/nettraf")"
	eq "2 KiB in, 100 B out in 1 s" "🔻2.0KB 🔺 100B" "$(VT_EPOCH=1001 NET_RX=1002048 NET_TX=20100 LO_BYTES=77777 sb-nettraf)"
	eq "25 MiB in 5 s" "🔻5.0MB 🔺   0B" "$(VT_EPOCH=1006 NET_RX=27216448 NET_TX=20100 sb-nettraf)"
	eq "the same second counts as one" "🔻 100B 🔺   0B" "$(VT_EPOCH=1006 NET_RX=27216548 NET_TX=20100 sb-nettraf)"
	# The interface went away and came back: counters restart from zero.
	eq "counter reset shows 0, not a negative" "🔻   0B 🔺   0B" "$(VT_EPOCH=1007 NET_RX=500 NET_TX=10 sb-nettraf)"
	eq "and counts on from the new base" "🔻 100B 🔺  10B" "$(VT_EPOCH=1008 NET_RX=600 NET_TX=20 sb-nettraf)"
}

t_sb_recording() {
	eq "not recording" "" "$(sb-recording)"
	mkdir -p "$XDG_CACHE_HOME" && echo ⏺️ >"$XDG_CACHE_HOME/recordingicon"
	eq "recording" ⏺️ "$(sb-recording)"
}

t_sb_help_icon_renew() {
	WM=cwm BLOCK_BUTTON=2 sb-help-icon >/dev/null
	logged '^pkill -HUP -xn cwm$'
}

t_sb_volume() {
	eq "half" "🔉50%" "$(sb-volume)"
	eq "loud" "🔊75%" "$(SND_LEVEL=0.750 sb-volume)"
	eq "quiet" "🔈10%" "$(SND_LEVEL=0.100 sb-volume)"
	eq "zero" "🔇" "$(SND_LEVEL=0.000 sb-volume)"
	eq "rounds to zero" "🔇" "$(SND_LEVEL=0.004 sb-volume)"
	eq "muted" "🔇" "$(SND_MUTE=1 sb-volume)"
	BLOCK_BUTTON=2 sb-volume >/dev/null
	logged '^sndioctl -q output.mute=!$'
	BLOCK_BUTTON=4 sb-volume >/dev/null
	logged '^sndioctl -q output.level=\+0.01$'
}

t_sb_clock() {
	# 2026-09-29 03:25 UTC, a Tuesday.
	eq "morning" "2026 Sep 29 (Tue) 🕒03:25" "$(VT_EPOCH=1790652300 sb-clock)"
	eq "noon hour" "2026 Sep 29 (Tue) 🕛12:10" "$(VT_EPOCH=1790683800 sb-clock)"
	eq "evening" "2026 Sep 29 (Tue) 🕚23:59" "$(VT_EPOCH=1790726340 sb-clock)"
}

# OpenBSD's wc prints each count as " %7lld" (usr.bin/wc/wc.c,
# format_and_print), so `wc -l` on a pipe gives "       0", not "0".
t_sb_mailbox() {
	printf '#!/bin/sh\nprintf " %%7d\\n" "$(grep -c "")"\n' >"$T/bin/wc"
	chmod +x "$T/bin/wc"
	box=$HOME/.local/share/mail/me/INBOX/new
	mkdir -p "$box"
	eq "no unread: nothing" "" "$(sb-mailbox)"
	eq "empty new/: no find error" "" "$(sb-mailbox 2>&1)"
	: >"$box/1"; : >"$box/2"
	eq "two unread" "📬2" "$(sb-mailbox)"
	# Middle click: the fork's sync where it is installed, else mutt-wizard's
	# (the Mac). The runner's wrappers and an installed Vertrice put the fork
	# on PATH: take those directories out and run the repository's block
	# directly to see the Mac's branch.
	nofork=
	for d in $(printf '%s\n' "$PATH" | tr : ' '); do
		[ -x "$d/vertrice-mail-sync" ] || nofork=$nofork${nofork:+:}$d
	done
	PATH=$nofork BLOCK_BUTTON=2 "$VT_SH" "$REPO/.local/bin/statusbar/sb-mailbox" >/dev/null
	logged '^detach mw -Y$'
	ln -s "$VT_MOCKS/_log" "$T/bin/vertrice-mail-sync"
	BLOCK_BUTTON=2 sb-mailbox >/dev/null
	logged '^detach vertrice-mail-sync$'
}

t_sb_music() {
	# The activated desktop may already run sb-mpdup outside this fixture.
	# Exercise the fixture's first-start branch without inspecting it.
	printf '#!/bin/sh\nexit 1\n' >"$T/bin/pgrep"
	chmod +x "$T/bin/pgrep"
	printf '%s\n' "Boards of Canada - Roygbiv" "[playing] #3/10   1:02/2:31 (41%)" \
		"volume: 80%   repeat: off   random: off   single: off   consume: off" \
		>"$VT_STATE/out.mpc"
	eq "playing: title only" "Boards of Canada - Roygbiv" "$(sb-music)"
	printf '%s\n' "Boards of Canada - Roygbiv" "[paused]  #3/10   1:02/2:31 (41%)" \
		"volume: 80%   repeat: off   random: off   single: off   consume: off" \
		>"$VT_STATE/out.mpc"
	eq "paused: title and pause sign" "Boards of Canada - Roygbiv ⏸" "$(sb-music)"
	printf '%s\n' "volume: 80%   repeat: off   random: off   single: off   consume: off" \
		>"$VT_STATE/out.mpc"
	eq "stopped: nothing" "" "$(sb-music)"
	printf '%s\n' "Song" "[playing] #1/1   0:01/1:00 (1%)" "volume: n/a" \
		"ERROR: Failed to decode" "more error text" >"$VT_STATE/out.mpc"
	eq "error lines cut" "Song" "$(sb-music)"
	BLOCK_BUTTON=5 sb-music >/dev/null
	logged '^mpc next$'
	waitfor 2 grep -q '^sb-mpdup' "$VT_STATE/log" || fail "sb-mpdup not started"
}

t_sb_music_watcher_detached() {
	printf '#!/bin/sh\nexit 1\n' >"$T/bin/pgrep"
	cat >"$T/bin/sb-mpdup" <<'EOF'
#!/bin/sh
echo $$ >"$VT_STATE/watcher.pid"
exec "$VT_REAL_SLEEP" 10
EOF
	chmod +x "$T/bin/pgrep" "$T/bin/sb-mpdup"
	printf '%s\n' 'Song' '[playing] #1/1' 'volume: 80%' >"$VT_STATE/out.mpc"
	# A real watcher waits indefinitely. It must not retain the bar's pipe.
	(sb-music | cat >"$T/music"; touch "$T/finished") & reader=$!
	finished=no
	waitfor 2 test -e "$T/finished" && finished=yes
	if waitfor 2 test -s "$VT_STATE/watcher.pid"; then
		kill "$(cat "$VT_STATE/watcher.pid")" 2>/dev/null || :
	else
		fail "fixture watcher did not start"
	fi
	wait "$reader"
	[ "$finished" = yes ] || fail "watcher held the status output pipe open"
	eq "music output" Song "$(cat "$T/music")"
}

# sb-doppler's pick: stock dmenu has no -r (the mock refuses it), so the
# answer is checked against the list instead.
t_sb_doppler_pick() {
	for v in mpv; do ln -s "$VT_MOCKS/_log" "$T/bin/$v"; done
	answers "NL: The Netherlands"
	BLOCK_BUTTON=2 sb-doppler >/dev/null
	notlogged 'refused'
	eq "location saved" "NL,The Netherlands" "$(cat "$XDG_CACHE_HOME/radar")"
	logged '^ftp -MV -o .*/doppler\.gif https://cdn\.knmi\.nl/'
	logged '^detach mpv '
	: >"$VT_STATE/log"; rm -f "$XDG_CACHE_HOME/radar" "$VT_STATE/dmenu.n"
	answers "Atlantis"
	BLOCK_BUTTON=2 sb-doppler >/dev/null
	[ -e "$XDG_CACHE_HOME/radar" ] && fail "a typed name not in the list was saved"
	notlogged '^ftp'
	return 0
}

# The key sheet is Super+F1: the cwmrc's bind lines in dmenu.
t_cwmrc_key_sheet() {
	has "Super+F1" "grep ^bind ~/.config/cwm/cwmrc | expand -t 4 | dmenu" \
		"$(awk '$2 == "4-F1"' "$REPO/.config/cwm/cwmrc")"
	eq "sb-help-icon" "❓" "$(sb-help-icon)"
}

# The keyboard's media keys act as in dwm: sndio volume and mute, the
# microphone, mpd, and the same brightness steps as Super+End/Home.
t_cwm_media_keys() {
	ln -s "$VT_MOCKS/_log" "$T/bin/sb-refresh"
	for pair in XF86AudioLowerVolume:'sndioctl -q output.level=-0.05' \
	    XF86AudioRaiseVolume:'sndioctl -q output.level=\+0.05' \
	    XF86AudioMute:'sndioctl -q output.mute=!' XF86AudioMicMute:'sndioctl -q input.mute=!' \
	    XF86AudioPrev:'mpc prev' XF86AudioNext:'mpc next' XF86AudioPlay:'mpc toggle' \
	    XF86AudioPause:'mpc pause' XF86AudioStop:'mpc stop'; do
		key=${pair%%:*}
		body=$(awk -v key="$key" '$1 == "bind-key" && $2 == key { sub(/^[^"]*"/, ""); sub(/"[^"]*$/, ""); print }' \
		    "$REPO/.config/cwm/cwmrc")
		[ -n "$body" ] || fail "$key unbound"
		: >"$VT_STATE/log"
		"$VT_SH" -c "$body"
		logged "^${pair#*:}\$"
	done
	for pair in XF86MonBrightnessDown:4-End XF86MonBrightnessUp:4-Home; do
		eq "${pair%%:*}" "$(awk -v key="${pair#*:}" '$2 == key { $1 = $2 = ""; print }' "$REPO/.config/cwm/cwmrc")" \
		    "$(awk -v key="${pair%%:*}" '$2 == key { $1 = $2 = ""; print }' "$REPO/.config/cwm/cwmrc")"
	done
}

t_cwm_optional_launchers() {
	cat >"$T/bin/ifinstalled" <<'EOF'
#!/bin/sh
echo "ifinstalled $*" >>"$VT_STATE/log"
exit "${VT_OPTIONAL_RC:-1}"
EOF
	chmod +x "$T/bin/ifinstalled"
	ln -s "$VT_MOCKS/_log" "$T/bin/passmenu"
	for pair in 4-e:neomutt 4S-e:abook 4-c:profanity 4S-n:newsboat 4S-d:pass; do
		key=${pair%:*}; program=${pair#*:}
		body=$(awk -v key="$key" '$2 == key' "$REPO/.config/cwm/cwmrc" | cut -d "'" -f2)
		: >"$VT_STATE/log"
		TERMINAL=xterm "$VT_SH" -c "$body" || :
		logged "^ifinstalled $program\$"
		notlogged '^xterm|^passmenu'
		: >"$VT_STATE/log"
		VT_OPTIONAL_RC=0 TERMINAL=xterm "$VT_SH" -c "$body"
		if [ "$program" = pass ]; then logged '^passmenu'; else logged "^xterm -e $program\$"; fi
	done
}

# sb-help-icon's left click: the manual in a terminal, not the LARBS PDF.
t_sb_help_icon_manual() {
	BLOCK_BUTTON=1 sb-help-icon >/dev/null
	logged '^detach xterm -e man vertrice$'
}
