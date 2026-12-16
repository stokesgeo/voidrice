# dmenuwifi, in a terminal (script(1)), with /etc/hostname.IF moved under
# $T (see derived). Scan lines as ifconfig.c's ieee80211_printnode() prints.

wifi_setup() {
	command -v script >/dev/null 2>&1 || skip "no script(1) to provide a terminal"
	mkdir -p "$T/etc"; : >"$T/etc/hostname.iwn0"; : >"$VT_STATE/doas.keepin"
	wifi=$(derived .local/bin/dmenuwifi dmenuwifi "s|/etc/hostname\.|$T/etc/hostname.|")
	fx ifconfig.scan <<EOF
		nwid "cafe net" chan 6 bssid 00:11:22:33:44:55 71% 54M privacy,short_slottime,wpa2
		nwid "cafe net" chan 11 bssid 00:11:22:33:44:66 40% 54M privacy,short_slottime,wpa2
		nwid FreeWifi chan 1 bssid 00:11:22:33:44:77 60% 54M short_slottime
		nwid "" chan 3 bssid 00:11:22:33:44:aa 30% 54M privacy,wpa2
		nwid \$(reboot) chan 2 bssid 00:11:22:33:44:dd -62dBm 54M privacy,wpa2
EOF
}
# wifi_run TYPED: run it in a terminal, typing TYPED there. A key is typed
# once stty has turned echo off (a case's own stty stays), so a slow start
# cannot make the terminal echo it.
wifi_run() {
	if [ ! -e "$T/bin/stty" ]; then
		cat >"$T/bin/stty" <<EOF
#!/bin/sh
$(PATH=$syspath command -v stty) "\$@" || exit
[ "\$1" != -echo ] || : >"$T/.noecho"
EOF
		chmod +x "$T/bin/stty"
	fi
	rm -f "$T/.noecho"
	( if [ -n "$1" ]; then waitfor 5 test -e "$T/.noecho"; else "$VT_REAL_SLEEP" 0.5; fi
	  printf '%s\n' "$1"; "$VT_REAL_SLEEP" 1 ) |
		pty "$VT_KSH $wifi" >"$T/tty.out" 2>&1
}

t_wifi_join_remember() {
	wifi_setup
	answers "🔒 cafe net" Yes
	wifi_run ' s3cret pass'
	eq "menu: one line per name, strongest first, hidden names left out" \
"🔒 cafe net
🔓 FreeWifi
🔒 \$(reboot)" "$(cat "$VT_STATE/menu.1")"
	logged '^doas ifconfig iwn0 join cafe net wpakey  s3cret pass$'
	hasnt "key not echoed" "s3cret" "$(cat "$T/tty.out")"
	eq "join line" 'join "cafe net" wpakey " s3cret pass"' "$(cat "$VT_STATE/doas.in")"
	notlogged '^doas install'	# the file exists: append only
}

# A fresh install has no hostname.if: after a yes it is made root's (640)
# with the join line and an address request, so the network joins at boot.
t_wifi_remember_new_file() {
	wifi_setup
	"$VT_REAL_RM" "$T/etc/hostname.iwn0"
	answers "🔒 cafe net" Yes
	wifi_run 'longenough'
	logged "^doas install -m 640 /dev/null $T/etc/hostname\\.iwn0\$"
	logged "^doas tee -a $T/etc/hostname\\.iwn0\$"
	eq "new file" 'join "cafe net" wpakey "longenough"
inet autoconf' "$(cat "$VT_STATE/doas.in")"
}

t_wifi_open_and_unsafe() {
	wifi_setup
	answers "🔓 FreeWifi" No
	wifi_run ''
	logged '^doas ifconfig iwn0 join FreeWifi$'
	notlogged '^doas tee'
	: >"$VT_STATE/log"; "$VT_REAL_RM" "$VT_STATE/dmenu.n"
	answers "🔒 \$(reboot)" Yes
	wifi_run 'longenough'
	logged '^doas ifconfig iwn0 join \$\(reboot\) wpakey longenough$'
	notlogged '^doas tee'	# netstart would eval it at boot
	: >"$VT_STATE/log"; "$VT_REAL_RM" "$VT_STATE/dmenu.n"
	answers "typed net"
	wifi_run ''
	notlogged 'join'	# only what was offered
}

# Super+Shift+w runs it; it reopens itself in a terminal for doas.
t_wifi_key_opens_terminal() {
	eq "cwm key" dmenuwifi "$(awk '$2 == "4S-w" { print $3 }' "$REPO/.config/cwm/cwmrc")"
	"$VT_KSH" "$REPO/.local/bin/dmenuwifi"
	logged "^xterm -name floatterm -geometry 64x4 -e $REPO/\\.local/bin/dmenuwifi\$"
}

t_wifi_restores_terminal_on_signal() {
	wifi_setup
	answers "🔒 cafe net"
	cat >"$T/bin/stty" <<'EOF'
#!/bin/sh
case $1 in
	-g) echo saved-terminal-state ;;
	-echo) kill -TERM "$PPID" ;;
	saved-terminal-state) echo terminal-restored >>"$VT_STATE/log" ;;
	*) exit 1 ;;
esac
EOF
	chmod +x "$T/bin/stty"
	wifi_run ''
	logged '^terminal-restored$'
	notlogged '^doas ifconfig iwn0 join'
}
