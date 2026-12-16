# hotplug-attach and hotplug-watch, theme, nightlight, scratch.

# The hotplug pair shares /var/db/hotplug-disk, which only root may write;
# here it is $T/hotplug-disk (see derived in lib.sh), made empty as
# vertrice-install makes it. Real entr watches it.
hp_setup() {
	command -v entr >/dev/null 2>&1 || skip "no entr on this host"
	# The handler reads the trigger and the fstab; both are root-owned paths,
	# so derive it with them rewritten and point the watcher at that copy.
	# The mock mount table has sd1 as the root disk, so sd0 in the fstab is
	# the removable disk.
	handler=$(derived .local/bin/usb-handler usb-handler \
		"s|/var/db/hotplug-disk|$T/hotplug-disk|g; s|/etc/fstab|$VT_STATE/fstab|g")
	watch=$(derived .local/bin/hotplug-watch hotplug-watch \
		"s|/var/db/hotplug-disk|$T/hotplug-disk|g")
	attach=$(derived .local/share/openbsd/hotplug-attach hotplug-attach \
		"s|/var/db/hotplug-disk|$T/hotplug-disk|g")
	: >"$T/hotplug-disk"
	printf '%s\n' '4f2a19c07d3e8b61.i /mnt/usb msdos rw,nodev,nosuid 0 0' >"$VT_STATE/fstab"
	# The handler skips while the real session is locked; the case is not
	# about the host's lock state, so pgrep says "not locked" here.
	printf '#!/bin/sh\nexit 1\n' >"$T/bin/pgrep"
	chmod +x "$T/bin/pgrep"
}
started() { DISPLAY=:0 USB_HANDLER=$handler "$VT_SH" "$watch" >/dev/null 2>&1 & wpid=$!; track "$wpid"; }
seen() { grep -q -- "$1" "$VT_STATE/log" 2>/dev/null; }
entrs() { "$VT_REAL_PGREP" -f "entr .*$handler" | wc -l | tr -d ' '; }
watching() { [ "$(entrs)" -ge 1 ]; }
usb_mounted() { seen '^doas -n /usr/local/bin/usbctl fstab /mnt/usb$'; }

t_hotplug_first_attach() {
	hp_setup
	started
	waitfor 5 watching || fail "entr never started"
	"$VT_REAL_SLEEP" 0.3
	notlogged 'usbctl fstab'
	"$VT_SH" "$attach" 2 sd0
	eq "file written" sd0 "$(cat "$T/hotplug-disk")"
	waitfor 5 usb_mounted || fail "known disk was not mounted"
	logged '^notify-send 💾 Mounted /mnt/usb$'
	"$VT_SH" "$attach" 2 sd2
	waitfor 5 seen '^notify-send 💾 Unknown disk sd2' || fail "no unknown-disk notice for sd2"
	"$VT_SH" "$attach" 3 iwn0
	"$VT_REAL_SLEEP" 0.5
	eq "non-disk device leaves the file" sd2 "$(cat "$T/hotplug-disk")"
}

t_hotplug_login_after_attach() {
	hp_setup
	: >"$VT_STATE/fstab"	# no known disk: only the event notice is in play
	# A disk was attached before this login: entr -p postpones the first run.
	"$VT_SH" "$attach" 2 sd0
	started
	waitfor 5 watching || fail "entr never started"
	"$VT_SH" "$attach" 2 sd2
	waitfor 5 seen '^notify-send 💾 Unknown disk sd2' || fail "no notice for a later attach"
	# entr runs one at a time: a first run at login would have come before.
	notlogged '^notify-send 💾 Unknown disk sd0'
	notlogged 'usbctl fstab'
}

t_hotplug_stops_with_session() {
	hp_setup
	started
	waitfor 5 watching || fail "entr never started"
	kill "$wpid"
	wait "$wpid" 2>/dev/null || :
	stopped() { [ "$(entrs)" -eq 0 ]; }
	waitfor 2 stopped || fail "entr survived its session job"
}

t_hotplug_attach_non_disk() {
	hp_setup
	"$VT_SH" "$attach" 3 iwn0
	"$VT_SH" "$attach" 5 uhidev0
	[ -s "$T/hotplug-disk" ] && fail "non-disk device wrote the file"
	return 0
}

# usb-handler run once: a present known disk is mounted through usbctl's
# fstab verb, without a password; a pathname line is not a known disk.
t_usb_handler_known_disk() {
	handler=$(derived .local/bin/usb-handler usb-handler \
		"s|/var/db/hotplug-disk|$T/hotplug-disk|g; s|/etc/fstab|$VT_STATE/fstab|g")
	echo sd0 >"$T/hotplug-disk"
	printf '%s\n' '4f2a19c07d3e8b61.i /mnt/usb msdos rw,nodev,nosuid 0 0' \
		'/dev/sd2i /mnt/other msdos rw,nodev,nosuid 0 0' >"$VT_STATE/fstab"
	printf '#!/bin/sh\nexit 1\n' >"$T/bin/pgrep"
	chmod +x "$T/bin/pgrep"
	DISPLAY=:0 "$VT_KSH" "$handler"
	logged '^doas -n /usr/local/bin/usbctl fstab /mnt/usb$'
	logged '^notify-send 💾 Mounted /mnt/usb$'
	notlogged '/mnt/other'
	notlogged '^doas /sbin/mount'
}

# theme writes escape sequences to /dev/tty*; here those are files under
# $T/dev, opened for append so a second write to one terminal shows.
th_setup() {
	mkdir -p "$XDG_CONFIG_HOME/x11" "$T/dev"
	ln -s "$REPO/.config/x11/themes" "$XDG_CONFIG_HOME/x11/themes"
	theme=$(derived .local/bin/theme theme \
		"s|> \"/dev/|>> \"$T/dev/|; s|\"/dev/|\"$T/dev/|g")
	: >"$T/dev/ttyp3"; : >"$T/dev/ttyq1"; : >"$T/dev/ttyC0"
	printf '%-8s\n' ttyp3 ttyC0 '??' ttyp3 ttyq1 >"$VT_STATE/ttys"
	printf '%s\n' 'fixture xterm 1 4 / 1 crw-rw-rw- rw ptyp3' \
		'fixture xterm 2 4 / 2 crw-rw-rw- rw ptyq1' >"$VT_STATE/pty-masters"
	printf '#!/bin/sh\ncat "$VT_STATE/pty-masters"\n' >"$T/bin/fstat"
	chmod +x "$T/bin/fstat"
}
# count TEXT FILE: how often TEXT occurs in FILE.
count() { awk -v s="$1" '{ n += gsub(s, "") } END { print n + 0 }' "$2"; }
esc=$(printf '\033')

t_theme_day() {
	th_setup
	DISPLAY=:0 "$VT_KSH" "$theme" day || fail "theme day failed"
	logged "^xrdb -merge $XDG_CONFIG_HOME/x11/themes/day\$"
	for t in p3 q1; do
		eq "tty$t: background once" 1 "$(count "]11;#f5f1e8" "$T/dev/tty$t")"
		eq "tty$t: foreground once" 1 "$(count "]10;#383642" "$T/dev/tty$t")"
		eq "tty$t: cursor once" 1 "$(count "]12;#b3261e" "$T/dev/tty$t")"
		eq "tty$t: 16 palette entries" 16 "$(count "]4;" "$T/dev/tty$t")"
		eq "tty$t: sequences start with ESC" 19 "$(count "$esc]" "$T/dev/tty$t")"
	done
	eq "console untouched" 0 "$(wc -c <"$T/dev/ttyC0" | tr -d ' ')"
	eq "state" day "$(cat "$XDG_CACHE_HOME/theme")"
}

t_theme_closed_tty_ignored() {
	th_setup
	echo ttyr7 >>"$VT_STATE/ttys"
	: >"$T/dev/ttyr7"
	DISPLAY=:0 "$VT_KSH" "$theme" day
	eq "no terminal master: do not open the stale tty" 0 "$(wc -c <"$T/dev/ttyr7" | tr -d ' ')"
}

t_theme_no_display() {
	th_setup
	"$VT_KSH" "$theme" night || fail "theme night failed"
	notlogged '^xrdb'
	eq "terminals still recoloured" 1 "$(count "]11;#17161d" "$T/dev/ttyp3")"
}

t_theme_toggle() {
	th_setup
	"$VT_KSH" "$theme" toggle
	eq "no state: day" day "$(cat "$XDG_CACHE_HOME/theme")"
	"$VT_KSH" "$theme" toggle
	eq "day: night" night "$(cat "$XDG_CACHE_HOME/theme")"
	eq "night sent" 1 "$(count "]11;#17161d" "$T/dev/ttyp3")"
	"$VT_KSH" "$theme" toggle
	eq "night: day" day "$(cat "$XDG_CACHE_HOME/theme")"
}

t_theme_auto() {
	th_setup
	# 2026-09-29 at 06:59, 07:00, 18:59 and 19:00 UTC.
	for c in 1790665140:night 1790665200:day 1790708340:day 1790708400:night; do
		VT_EPOCH=${c%:*} "$VT_KSH" "$theme" auto
		eq "auto at ${c%:*}" "${c#*:}" "$(cat "$XDG_CACHE_HOME/theme")"
	done
	"$VT_KSH" "$theme" dusk 2>/dev/null; eq "unknown word: exit 1" 1 "$?"
}

t_theme_clock_stops_with_session() {
	th_setup
	printf '#!/bin/sh\nexit 1\n' >"$T/bin/pgrep"
	cat >"$T/bin/sleep" <<'EOF'
#!/bin/sh
echo $$ >"$VT_STATE/timer.pid"
exec "$VT_REAL_SLEEP" "$@"
EOF
	chmod +x "$T/bin/pgrep" "$T/bin/sleep"
	DISPLAY=:0 "$VT_KSH" "$theme" clock >/dev/null 2>&1 & pid=$!; track "$pid"
	waitfor 3 test -s "$VT_STATE/timer.pid" || fail "theme timer never started"
	timer=$(cat "$VT_STATE/timer.pid"); track "$timer"
	kill "$pid"
	waitfor 2 gone "$pid" || fail "theme ignored session termination"
	wait "$pid" 2>/dev/null || :
	waitfor 2 gone "$timer" || fail "theme left its timer running"
}

t_nightlight() {
	state=$XDG_CACHE_HOME/nightlight
	nightlight
	logged '^sct 4000$'
	logged '^notify-send 🌙 Night light 4000 K$'
	[ -f "$state" ] || fail "on: no state file"
	: >"$VT_STATE/log"
	nightlight
	logged '^sct $'
	logged '^notify-send 🌞 Night light off$'
	[ -f "$state" ] && fail "off: state file left"
	nightlight 3200
	logged '^sct 3200$'
	: >"$VT_STATE/log"
	nightlight 2700
	logged '^sct 2700$'
	[ -f "$state" ] || fail "a new temperature while on keeps it on"
	rm -f "$state"; echo 1 >"$VT_STATE/rc.sct"; : >"$VT_STATE/log"
	nightlight
	[ -f "$state" ] && fail "sct failed but state says on"
	notlogged '^notify-send'
}

# rectoggle: the microphone and camera together, through doas sysctl.
t_rectoggle() {
	has "Super+Ctrl+F6" "-e rectoggle" "$(awk '$2 == "4C-F6"' "$REPO/.config/cwm/cwmrc")"
	rectoggle
	logged '^doas sysctl kern.audio.record=1 kern.video.record=1$'
	logged '^notify-send 🎙️ Microphone and camera on$'
	eq "camera on" 1 "$(sysctl -n kern.video.record)"
	rectoggle
	logged '^doas sysctl kern.audio.record=0 kern.video.record=0$'
	logged '^notify-send 🎙️ Microphone and camera off$'
	echo 1 >"$VT_STATE/rc.doas"; : >"$VT_STATE/log"
	rectoggle 2>/dev/null
	notlogged '^notify-send'
	eq "a failed doas changes nothing" 0 "$(sysctl -n kern.audio.record)"
}

t_scratch() {
	scratch term
	logged '^xterm -name spterm -geometry 120x34$'
	scratch calc
	logged '^xterm -name spcalc -geometry 50x20 -e bc -l$'	# OpenBSD's bc has no -q
	scratch claude
	logged '^xterm -name spclaude -geometry 132x36 -e vertrice-claude$'
	# floatterm spells the options st's way for st.
	TERMINAL=st scratch calc
	logged '^st -n spcalc -g 50x20 -e bc -l$'
	# Hide by iconifying and show by activating, so cwm keeps the window
	# (cwm's xevents.c: a real unmap of a window it has not hidden
	# unmanages it; seen on Xvfb, where it came back placed anew).
	echo "0x1 spterm 1" >"$VT_STATE/windows"
	scratch term
	logged '^xdotool windowminimize 0x1$'
	echo "0x2 spcalc 0" >"$VT_STATE/windows"
	scratch calc
	logged '^xdotool windowactivate 0x2$'
	notlogged 'windowunmap|windowmap'
	# The name is matched whole: spterm2 is not the scratchpad.
	echo "0x3 spterm2 1" >"$VT_STATE/windows"; : >"$VT_STATE/log"
	scratch term
	logged '^xterm -name spterm'
	scratch 2>/dev/null; eq "no argument: exit 1" 1 "$?"
}

# linkhandler and dmenuhandler download into a new private directory, never
# to a name in /tmp that the URL chose (a planted symlink would be followed).
lh_setup() {
	echo data | fx out.ftp	# what the ftp mock writes to its -o file
	for v in nsxiv zathura; do ln -s "$VT_MOCKS/_log" "$T/bin/$v"; done
}
# private DIR: DIR is not /tmp itself, and is a directory only its owner may enter.
private() {
	[ "$1" != /tmp ] && [ -d "$1" ] &&
		[ "$(ls -ld "$1" | cut -c1-10)" = drwx------ ] || fail "not a private directory: $1"
}

t_linkhandler_private_tmp() {
	lh_setup
	linkhandler "https://example.org/a/b/pic.png"
	waitfor 5 grep -q '^nsxiv' "$VT_STATE/log" || fail "nsxiv never ran"
	f=$(sed -n 's/^nsxiv -a //p' "$VT_STATE/log")
	eq "file keeps its name" pic.png "${f##*/}"
	private "${f%/*}"
	[ -s "$f" ] || fail "downloaded file missing"
	rm -rf "${f%/*}"
}

t_dmenuhandler_private_tmp() {
	lh_setup
	answers PDF
	dmenuhandler "https://example.org/doc.pdf"
	f=$(sed -n 's/^zathura //p' "$VT_STATE/log")
	eq "file keeps its name" doc.pdf "${f##*/}"
	private "${f%/*}"
	rm -rf "${f%/*}"
}

# xdg-open defaults: the repository's mimeapps.list and .desktop files,
# through mock/xdg-open (xdg-utils 1.2.1's generic lookup). Every Exec
# program must be found on PATH; terminal programs open in $TERMINAL.
xo_setup() {
	command -v file >/dev/null 2>&1 || skip "no file(1) on this host"
	mkdir -p "$XDG_CONFIG_HOME" "$HOME/.local/share"
	ln -s "$REPO/.config/mimeapps.list" "$XDG_CONFIG_HOME/mimeapps.list"
	ln -s "$REPO/.local/share/applications" "$HOME/.local/share/applications"
	for v in nsxiv zathura mpv transadd rssadd; do
		ln -s "$VT_MOCKS/_log" "$T/bin/$v"
	done
}

t_xdgopen_defaults() {
	xo_setup
	# neomutt and nvim are in pkglist but may be missing where the tests run;
	# the terminal entries only need them to be installed.
	for v in neomutt nvim; do
		command -v $v >/dev/null 2>&1 || ln -s "$VT_MOCKS/_log" "$T/bin/$v"
	done
	printf '%%PDF-1.4\n' >"$T/doc.pdf"
	printf '\211PNG\r\n\032\n\0\0\0\rIHDR\0\0\0\1\0\0\0\1\10\2\0\0\0' >"$T/pic.png"
	printf 'hello\n' >"$T/notes.txt"
	xdg-open "$T/doc.pdf" || fail "pdf did not open"
	logged "^zathura $T/doc\.pdf$"
	xdg-open "$T/pic.png" || fail "png did not open"
	logged "^nsxiv -a $T/pic\.png$"
	xdg-open "$T/notes.txt" || fail "text did not open"
	logged "^xterm -e nvim $T/notes\.txt$"
	xdg-open "$T" || fail "directory did not open"
	logged "^xterm -e lfub $T$"
	xdg-open "magnet:?xt=urn:btih:abc" || fail "magnet did not open"
	logged '^transadd magnet:\?xt=urn:btih:abc$'
	xdg-open "mailto:a@example.org" || fail "mailto did not open"
	logged '^xterm -e neomutt mailto:a@example\.org$'
}

t_xdgopen_every_entry_resolves() {
	xo_setup
	for v in nvim lfub neomutt; do ln -s "$VT_MOCKS/_log" "$T/bin/$v"; done
	for f in "$REPO"/.local/share/applications/*.desktop; do
		e=$(sed -n 's/^Exec=//p' "$f")
		case ${e%% *} in */*) fail "${f##*/}: Exec names a path: $e" ;; esac
		command -v "${e%% *}" >/dev/null || fail "${f##*/}: ${e%% *} not found"
	done
	for d in $(sed -n 's/^[a-z-]*\/[^=]*=\([^;]*\).*/\1/p' "$REPO/.config/mimeapps.list"); do
		[ -f "$REPO/.local/share/applications/$d" ] || fail "mimeapps.list names a missing $d"
	done
}

# Record argument boundaries and cwd, not a flattened shell command. The
# launcher is synchronous ONLY in these fault/contract tests.
op_setup() {
	cat >"$T/bin/detach" <<'EOF'
#!/bin/sh
printf '%s\n' "$PWD" "$#" "$@" >"$VT_STATE/launch"
[ "${OP_LAUNCH_FAIL:-0}" = 0 ] || { echo 'launcher test failure' >&2; exit 23; }
EOF
	chmod +x "$T/bin/detach"
	for v in sent browser; do ln -s "$VT_MOCKS/_log" "$T/bin/$v"; done
}
op_call() {
	input=$1 target=$2 viewer=${3:-xdg-open} cwd=${4:-$PWD}
	rm -f "$VT_STATE/launch"
	opout "$input" || fail "opout $input"
	eq "exact launch: $input" "$cwd
2
$viewer
$target" "$(cat "$VT_STATE/launch")"
}
# What opout opens for each source; it works from the source's folder.
t_opout() {
	op_setup
	mkdir -p nested elsewhere sub 'deck dir'
	(cd elsewhere && op_call '../nested/a page.md' "$T/nested/a page.pdf" xdg-open "$T/nested")
	op_call -dash.md "$T/-dash.pdf" xdg-open "$T"
	for ext in ms mom 1; do op_call "doc.$ext" "$T/doc.pdf" xdg-open "$T"; done
	op_call thesis.tex "$T/out/thesis.pdf" xdg-open "$T"
	# A root comment, relative to the file, names the document latexmk built.
	: >main.tex
	printf '%% root = ../main.tex\n' >sub/chapter.tex
	op_call sub/chapter.tex "$T/out/main.pdf" xdg-open "$T"
	BROWSER=browser op_call page.html "$T/page.html" browser "$T"
	op_call 'deck dir/talk.sent' ./talk.sent sent "$T/deck dir"
	rm -f "$VT_STATE/launch"
	opout notes.txt 2>"$T/err" && fail 'opened a .txt'
	has 'says why' 'no output known' "$(cat "$T/err")"
	[ ! -e "$VT_STATE/launch" ] || fail 'launched for .txt'
}

# otp's add path: scan, insert under a temporary name, ask for the real
# name, rename to NAME-otp. Upstream's "prinf" typo fed the name prompt
# from a command that does not exist.
t_otp_add() {
	export PASSWORD_STORE_DIR="$T/store"; mkdir -p "$PASSWORD_STORE_DIR"
	for v in pass maim xclip; do ln -s "$VT_MOCKS/_log" "$T/bin/$v"; done
	printf '#!/bin/sh\necho "QR-Code:otpauth://totp/x?secret=ABC"\n' >"$T/bin/zbarimg"
	printf '#!/bin/sh\nexit 0\n' >"$T/bin/pkg_info"	# ifinstalled: pass-otp, zbar
	chmod +x "$T/bin/zbarimg" "$T/bin/pkg_info"
	answers "🆕add" github
	otp 2>"$T/err"
	logged '^pass otp insert otp-test-script$'
	logged '^pass mv otp-test-script github-otp$'
	hasnt "no missing command" "not found" "$(cat "$T/err")"
}

# passmenu runs the package's example script, which is installed mode 444
# (INSTALL_DATA), through bash.
t_passmenu_wrapper() {
	printf '#!/bin/sh\necho "bash $*" >>"$VT_STATE/log"\n' >"$T/bin/bash"
	chmod +x "$T/bin/bash"
	passmenu --type
	logged "^bash /usr/local/share/examples/password-store/dmenu/passmenu --type\$"
}

# ImageMagick 6 (the package) has convert and mogrify, no magick. The
# host may have ImageMagick 7: mocks stand in either way.
im_setup() {
	for v in convert mogrify ffmpeg; do ln -s "$VT_MOCKS/_log" "$T/bin/$v"; done
	printf '#!/bin/sh\nexit 0\n' >"$T/bin/pkg_info"
	printf '#!/bin/sh\necho "magick $*" >>"$VT_STATE/log"; exit 127\n' >"$T/bin/magick"
	chmod +x "$T/bin/pkg_info" "$T/bin/magick"
}

t_nsxiv_rotate_flip() {
	im_setup
	for k in r R f; do
		echo "$T/pic.jpg" | "$VT_SH" "$REPO/.config/nsxiv/exec/key-handler" "$k"
	done
	logged "^mogrify -rotate 90 $T/pic\.jpg\$"
	logged "^mogrify -rotate -90 $T/pic\.jpg\$"
	logged "^mogrify -flop $T/pic\.jpg\$"
	notlogged '^magick'
}

# The other keys, on marked images (one path a line on stdin). kh KEY
# FILE...: Ctrl-x then KEY, in $T. xclip keeps what it was given.
kh() {
	k=$1; shift
	printf '%s\n' "$@" | (cd "$T" && "$VT_SH" "$REPO/.config/nsxiv/exec/key-handler" "$k")
}
kh_setup() {
	mkdir -p "$T/pics" "$T/dest" "$XDG_CONFIG_HOME/shell"
	printf 'pc %s/dest # pictures\nno %s/missing\n' "$T" "$T" >"$XDG_CONFIG_HOME/shell/bm-dirs"
	for f in a.jpg 'b c.png'; do printf '%s\n' "$f" >"$T/pics/$f"; done
	printf '#!/bin/sh\necho "xclip $*" >>"$VT_STATE/log"; cat >"$VT_STATE/clip"\n' >"$T/bin/xclip"
	chmod +x "$T/bin/xclip"
	ln -s "$VT_MOCKS/_log" "$T/bin/setbg"
}

t_nsxiv_copy_move() {
	kh_setup
	answers "$T/dest"
	kh c pics/a.jpg 'pics/b c.png'
	waitfor 2 test -f "$T/dest/b c.png" || fail "not copied"
	eq "one question for all" 1 "$(cat "$VT_STATE/dmenu.n")"
	eq "bookmarks offered, comments cut" "$T/dest
$T/missing" "$(cat "$VT_STATE/menu.1")"
	[ -f "$T/pics/a.jpg" ] && [ -f "$T/dest/a.jpg" ] || fail "copy left a file out"
	for f in a.jpg 'b c.png'; do
		waitfor 2 grep -qxF "notify-send -i $T/pics/$f pics/$f copied to $T/dest." "$VT_STATE/log" ||
			fail "no notice for $f"
	done
	rm -f "$VT_STATE/dmenu.n" "$T/dest/"*
	answers "$T/dest"
	kh m pics/a.jpg
	waitfor 2 test -f "$T/dest/a.jpg" || fail "not moved"
	[ ! -e "$T/pics/a.jpg" ] || fail "move kept the original"
	rm -f "$VT_STATE/dmenu.n"; : >"$VT_STATE/log"
	answers "$T/missing"
	kh m 'pics/b c.png'
	logged "^notify-send $T/missing is not a directory, cancelled\.\$"
	[ -f "$T/pics/b c.png" ] || fail "cancelled move took the file"
}

t_nsxiv_yank_names() {
	kh_setup
	kh y 'pics/b c.png'
	waitfor 2 grep -q '^notify-send pics/b c.png copied to clipboard$' "$VT_STATE/log" ||
		fail "no notice for the name"
	logged '^xclip -selection clipboard$'
	eq "the name, no newline" "b c.png." "$(cat "$VT_STATE/clip"; echo .)"
	kh Y 'pics/b c.png'
	waitfor 2 grep -q "^notify-send $T/pics/b c.png copied to clipboard\$" "$VT_STATE/log" ||
		fail "no notice for the path"
	eq "the full path, no newline" "$T/pics/b c.png." "$(cat "$VT_STATE/clip"; echo .)"
}

t_nsxiv_delete_wallpaper() {
	kh_setup
	answers No
	kh d pics/a.jpg
	logged '^dmenu -i -p Really delete pics/a.jpg\?$'
	eq "asked No or Yes, No first" "No
Yes" "$(cat "$VT_STATE/menu.1")"
	[ -f "$T/pics/a.jpg" ] || fail "No deleted the file"
	rm -f "$VT_STATE/dmenu.n"; answers Yes
	kh d pics/a.jpg
	[ ! -e "$T/pics/a.jpg" ] || fail "Yes kept the file"
	logged '^notify-send pics/a\.jpg deleted\.$'
	kh w 'pics/b c.png'
	waitfor 2 grep -q '^setbg pics/b c.png$' "$VT_STATE/log" || fail "w did not set the wallpaper"
}

# dmenuunicode (Super+grave): the character files in dmenu, text from ";" on
# cut; the pick's first word goes to the clipboard, or is typed with an
# argument.
t_dmenuunicode() {
	printf '#!/bin/sh\necho "xclip $*" >>"$VT_STATE/log"; cat >"$VT_STATE/clip"\n' >"$T/bin/xclip"
	chmod +x "$T/bin/xclip"
	answers '😀 grinning face'
	dmenuunicode || fail "dmenuunicode failed"
	logged '^dmenu -i -l 30$'
	grep -qx '😀 grinning face' "$VT_STATE/menu.1" || fail "emoji not offered"
	grep -q ' accessible-icon$' "$VT_STATE/menu.1" || fail "font-awesome not offered, or not cut at ;"
	hasnt "no ; left" ";" "$(cat "$VT_STATE/menu.1")"
	eq "the character alone" "😀." "$(cat "$VT_STATE/clip"; echo .)"
	logged "^notify-send '😀' copied to clipboard\.\$"
	: >"$VT_STATE/log"; rm -f "$VT_STATE/dmenu.n" "$VT_STATE/clip"
	answers '😀 grinning face'
	dmenuunicode insert
	logged '^xdotool type 😀$'
	[ ! -e "$VT_STATE/clip" ] || fail "insert also copied"
	: >"$VT_STATE/log"; rm -f "$VT_STATE/dmenu.n"
	answers
	dmenuunicode; eq "Escape: exit 0" 0 "$?"
	notlogged '^xclip|^xdotool|^notify-send'
}

t_slider_convert() {
	im_setup
	cd "$T" || fail "no dir"
	: >img.png
	printf '00:00:00\timg.png\n00:00:03\tHello\n' >list
	slider -i list >/dev/null 2>&1
	logged '^convert -size 1920x1080 canvas:black -gravity center img\.png -resize 1920x1080 -composite '
	logged '^convert -size 1920x1080 -background black -fill white -font Sans -pointsize 150 -gravity center label:Hello '
	logged '^ffmpeg -hide_banner -y -f concat -safe 0 -i '
	notlogged '^magick'
}

# No audio: the last slide shows for -e seconds, else 5.
t_slider_last_slide() {
	im_setup
	cd "$T" || fail "no dir"
	printf '00:00:00\tOne\n00:00:03\tTwo\n' >list
	prep=$XDG_CACHE_HOME/slider/list/list.prep
	slider -i list >/dev/null 2>&1
	eq "default" "duration 5" "$(grep '^duration' "$prep" | tail -n 1)"
	slider -i list -e 10 >/dev/null 2>&1
	eq "-e 10" "duration 10" "$(grep '^duration' "$prep" | tail -n 1)"
}

# Mirroring onto DP-1 keeps eDP-1 as the other display: one name inside
# another is not the same name.
t_displayselect_mirror_names() {
	for v in xrandr setbg; do ln -s "$VT_MOCKS/_log" "$T/bin/$v"; done
	fx out.xrandr <<'EOF'
eDP-1 connected primary 1920x1080+0+0 (normal left inverted right x axis y axis) 309mm x 174mm
   1920x1080     60.00*+
DP-1 connected (normal left inverted right x axis y axis)
   2560x1440     59.95 +
EOF
	answers multi-monitor yes DP-1
	displayselect >/dev/null 2>&1
	logged '^xrandr --output DP-1 --auto --scale 1\.0x1\.0 --output eDP-1 --auto --same-as DP-1 '
}

# The mirror scale comes from each screen's preferred mode. The sed range
# that finds DP-1's modes also started at DP-1-1 (an MST port) and ran to
# the end, so DP-1's "resolution" was the last line's first word.
t_displayselect_mirror_prefix() {
	for v in xrandr setbg; do ln -s "$VT_MOCKS/_log" "$T/bin/$v"; done
	fx out.xrandr <<'EOF'
eDP-1 connected primary 1280x720+0+0 (normal left inverted right x axis y axis) 309mm x 174mm
   1280x720      60.00*+
DP-1 connected (normal left inverted right x axis y axis)
   2560x1440     59.95 +
DP-1-1 disconnected (normal left inverted right x axis y axis)
HDMI-1 disconnected (normal left inverted right x axis y axis)
EOF
	answers multi-monitor yes DP-1
	displayselect >/dev/null 2>&1
	logged '^xrandr --output DP-1 --auto --scale 1\.0x1\.0 --output eDP-1 --auto --same-as DP-1 --scale 2\.0+x2\.0+$'
}

# Two screens take the two-screen questions, with OpenBSD's wc too: it pads
# its count (" %7lld", usr.bin/wc/wc.c), and "       2" is not the case 2).
t_displayselect_two_padded_wc() {
	for v in xrandr setbg; do ln -s "$VT_MOCKS/_log" "$T/bin/$v"; done
	printf '#!/bin/sh\nprintf " %%7d\\n" "$(grep -c "")"\n' >"$T/bin/wc"; chmod +x "$T/bin/wc"
	fx out.xrandr <<'EOF'
eDP-1 connected primary 1920x1080+0+0 (normal left inverted right x axis y axis) 309mm x 174mm
   1920x1080     60.00*+
DP-1 connected (normal left inverted right x axis y axis)
   2560x1440     59.95 +
EOF
	answers multi-monitor yes DP-1
	displayselect >/dev/null 2>&1
	logged '^dmenu -i -p Mirror displays\?$'
	logged '^xrandr --output DP-1 --auto --scale 1\.0x1\.0 --output eDP-1 --auto --same-as DP-1 '
}

# A selected area is grabbed from $DISPLAY, as the whole screen is.
t_dmenurecord_selected_display() {
	ln -s "$VT_MOCKS/_log" "$T/bin/ffmpeg"
	printf '#!/bin/sh\necho "10 20 300 200"\n' >"$T/bin/slop"; chmod +x "$T/bin/slop"
	DISPLAY=:1 dmenurecord selected
	waitfor 5 grep -q '^ffmpeg' "$VT_STATE/log" || fail "ffmpeg never ran"
	logged '^ffmpeg -f x11grab -framerate 30 -video_size 300x200 -i :1\+10,20 '
}

# noisereduce names the tool that is missing, and its errors exit 1.
t_noisereduce_errors() {
	ln -s "$VT_MOCKS/_log" "$T/bin/ffmpeg"
	printf '#!/bin/sh\nexit 1\n' >"$T/bin/pkg_info"; chmod +x "$T/bin/pkg_info"
	noisereduce in out 2>"$T/err"; eq "no sox: exit" 1 "$?"
	eq "no sox: message" "We require 'sox' but it's not installed." "$(cat "$T/err")"
	ln -s "$VT_MOCKS/_log" "$T/bin/sox"
	noisereduce >/dev/null; eq "no arguments: exit" 1 "$?"
	noisereduce missing out >/dev/null; eq "no input file: exit" 1 "$?"
}

# booksplit tags every track with the total, the last one too.
t_booksplit_total() {
	ln -s "$VT_MOCKS/_log" "$T/bin/ffmpeg"
	: >book.mp3
	printf '00:00:00\tOne\n00:10:00\tTwo\n' >tc
	printf 'Book\nMe\n2020\n' | booksplit book.mp3 tc >/dev/null
	logged 'track=1 -metadata total=2 '
	logged 'track=2 -metadata total=2 '
}
# OpenBSD's wc pads its count (" %7lld", usr.bin/wc/wc.c), which went into
# the tag as "       2". The ffmpeg stand-in logs each argument in [].
t_booksplit_total_padded_wc() {
	printf '#!/bin/sh\nprintf " %%7d\\n" "$(grep -c "")"\n' >"$T/bin/wc"
	printf '#!/bin/sh\nfor a; do printf "[%%s]" "$a"; done >>"$VT_STATE/log"; echo >>"$VT_STATE/log"\n' >"$T/bin/ffmpeg"
	chmod +x "$T/bin/wc" "$T/bin/ffmpeg"
	: >book.mp3
	printf '00:00:00\tOne\n00:10:00\tTwo\n' >tc
	printf 'Book\nMe\n2020\n' | booksplit book.mp3 tc >/dev/null
	eq "every track tagged total=2" 2 "$(grep -o '\[total=2\]' "$VT_STATE/log" | wc -l | tr -d ' ')"
	notlogged '\[total= '
}

# otp's add: the scanned secret goes in under a placeholder, then is renamed.
# The pass stand-in keeps entries as files in $T/store; its mv fails on a
# destination that reads as options, as pass does (password-store.sh,
# cmd_copy_move: getopt, then "Usage" unless two paths are left).
otp_setup() {
	mkdir -p "$T/store"
	cat >"$T/bin/pass" <<'EOF'
#!/bin/sh
echo "pass $*" >>"$VT_STATE/log"
s=$T/store
case $1 in
otp) [ "$2" = insert ] && cat >"$s/$3" ;;
mv) case $3 in -*) echo "Usage: pass mv [--force,-f] old-path new-path" >&2; exit 1 ;; esac
    [ -f "$s/$2" ] && mv "$s/$2" "$s/$3" ;;
rm) rm -f "$s/$3" ;;
esac
EOF
	for p in pass-otp maim zbar xclip; do ln -s "$VT_MOCKS/_log" "$T/bin/$p"; done
	printf '#!/bin/sh\necho "QR-Code:otpauth://totp/x?secret=ABC"\n' >"$T/bin/zbarimg"
	chmod +x "$T/bin/pass" "$T/bin/zbarimg"
	export PASSWORD_STORE_DIR=$T/store
}
t_otp_add_named() {
	otp_setup
	answers 🆕add 'two words' github
	otp >/dev/null 2>&1
	eq "stored under its name" "otpauth://totp/x?secret=ABC" "$(cat "$T/store/github-otp" 2>/dev/null)"
	logged '^notify-send Successfully added\. github-otp has been created\.$'
}
# Three tries without a good name: the placeholder goes, so the secret is
# not kept, and that must not be reported as added.
t_otp_add_unnamed() {
	otp_setup
	answers 🆕add	# then Escape at every name prompt
	otp >/dev/null 2>&1
	notlogged '^notify-send Successfully added'
	logged '^notify-send OTP not added\. '
	eq "no placeholder left" "" "$(ls "$T/store")"
}
