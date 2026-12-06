# The Mac's desktop: theme's Darwin branch, the bar (sketchybar/), the
# window manager's keys (aerospace/), Caps Lock (karabiner/) and Ghostty.
# uname, defaults, osascript and sketchybar are generic mocks in $T/bin;
# th_setup and count are in desktop.sh.

# mac_setup [dark]: a Mac, light, or dark with "dark".
mac_setup() {
	th_setup
	for c in uname defaults osascript sketchybar; do ln -s "$VT_MOCKS/_log" "$T/bin/$c"; done
	echo Darwin >"$VT_STATE/out.uname"
	if [ "$1" = dark ]; then echo Dark >"$VT_STATE/out.defaults"
	else echo 1 >"$VT_STATE/rc.defaults"; fi
}
# pal NAME KEY: a colour of the palette x11/themes/NAME.
pal() { sed -n "s/^\*\.$2: //p" "$REPO/.config/x11/themes/$1"; }

t_darwin_desktop_theme_auto() {
	mac_setup dark
	"$VT_KSH" "$theme" auto || fail "theme auto failed"
	eq "state" night "$(cat "$XDG_CACHE_HOME/theme")"
	notlogged '^osascript'
	notlogged '^xrdb'
	# Ghostty's two themes, from the palettes: 16 colours, text, cursor.
	for p in day night; do
		g=$XDG_CONFIG_HOME/ghostty/themes/vertrice-$p
		[ -f "$g" ] || fail "no Ghostty theme $p"
		cmp -s "$g" "$REPO/.config/ghostty/themes/vertrice-$p" || fail "shipped $p theme differs from its palette"
		eq "$p palette" 16 "$(grep -c '^palette = [0-9]*=#' "$g")"
		has "$p colour 4" "palette = 4=$(pal "$p" color4)" "$(cat "$g")"
		has "$p background" "background = $(pal "$p" background)" "$(cat "$g")"
		has "$p foreground" "foreground = $(pal "$p" foreground)" "$(cat "$g")"
		has "$p cursor" "cursor-color = $(pal "$p" cursorColor)" "$(cat "$g")"
		eq "$p lines" 20 "$(wc -l <"$g" | tr -d ' ')"
	done
	bg=$(pal night background) fg=$(pal night foreground)
	logged "^sketchybar --bar color=0xff${bg#\#} --set /\.\*/ label.color=0xff${fg#\#}\$"
	# No terminal is sent colours (Ghostty switches itself), and nothing
	# of the X desktop is written.
	for t in p3 q1; do eq "tty$t untouched" 0 "$(wc -c <"$T/dev/tty$t" | tr -d ' ')"; done
	[ -e "$XDG_CONFIG_HOME/dunst" ] && fail "dunst written on the Mac"
	[ -e "$XDG_CONFIG_HOME/gtk-3.0" ] && fail "GTK written on the Mac"
	echo 1 >"$VT_STATE/rc.defaults"; rm "$VT_STATE/out.defaults"
	"$VT_KSH" "$theme" auto
	eq "light: day" day "$(cat "$XDG_CACHE_HOME/theme")"
	logged "^sketchybar --bar color=0xff$(pal day background | tr -d '#') "
}

# day, night and toggle set macOS's appearance, only when it changes.
t_darwin_desktop_theme_set() {
	mac_setup
	"$VT_KSH" "$theme" day
	notlogged '^osascript'
	eq "day" day "$(cat "$XDG_CACHE_HOME/theme")"
	"$VT_KSH" "$theme" night
	logged '^osascript -e tell application "System Events" to tell appearance preferences to set dark mode to true$'
	eq "night" night "$(cat "$XDG_CACHE_HOME/theme")"
	: >"$VT_STATE/log"
	echo Dark >"$VT_STATE/out.defaults"; rm "$VT_STATE/rc.defaults"
	"$VT_KSH" "$theme" toggle
	logged 'set dark mode to false$'
	eq "toggle from dark" day "$(cat "$XDG_CACHE_HOME/theme")"
}

# clock and wal are the X220's: macOS keeps the clock itself.
t_darwin_desktop_theme_clock() {
	mac_setup
	"$VT_KSH" "$theme" clock 2>/dev/null; eq "clock: X only" 1 "$?"
	[ -e "$XDG_CACHE_HOME/theme" ] && fail "clock wrote the state"
	notlogged '^(osascript|sketchybar)'
	"$VT_KSH" "$theme" wal 2>/dev/null; eq "wal: X only" 1 "$?"
}

# Ghostty's theme names are the files theme writes.
t_darwin_desktop_ghostty() {
	mac_setup
	"$VT_KSH" "$theme" auto
	c=$REPO/.config/ghostty/config
	eq "theme line" "theme = light:vertrice-day,dark:vertrice-night" "$(grep '^theme' "$c")"
	for p in day night; do
		[ -f "$XDG_CONFIG_HOME/ghostty/themes/vertrice-$p" ] || fail "no theme file for $p"
	done
	eq "font as xterm's" "font-family = IBM Plex Mono" "$(grep '^font-family' "$c")"
}

# block turns SketchyBar's clicks and scrolls into $BLOCK_BUTTON, as
# dwmblocks sets it, and hides an item whose block prints nothing.
t_darwin_desktop_block() {
	ln -s "$VT_MOCKS/_log" "$T/bin/sketchybar"
	printf '#!/bin/sh\necho "b$BLOCK_BUTTON"\necho second\n' >"$T/bin/sb-fake"
	printf '#!/bin/sh\necho\n' >"$T/bin/sb-empty"
	chmod +x "$T/bin/sb-fake" "$T/bin/sb-empty"
	blk=$REPO/.config/sketchybar/block
	[ -x "$blk" ] || fail "block is not executable"
	for c in routine:::b mouse.clicked:left:none:b1 mouse.clicked:left:shift:b6 \
	    mouse.clicked:left:shift,cmd:b6 mouse.clicked:right:none:b3 \
	    mouse.clicked:other:none:b2 mouse.scrolled:::b5; do
		IFS=: read -r s b m want <<EOF
$c
EOF
		: >"$VT_STATE/log"
		NAME=sb-fake SENDER=$s BUTTON=$b MODIFIER=$m "$VT_SH" "$blk"
		eq "$c" "sketchybar --set sb-fake drawing=on label=$want" "$(cat "$VT_STATE/log")"
	done
	: >"$VT_STATE/log"
	NAME=sb-fake SENDER=mouse.scrolled SCROLL_DELTA=3 "$VT_SH" "$blk"
	logged 'label=b4$'
	: >"$VT_STATE/log"
	NAME=sb-empty SENDER=routine "$VT_SH" "$blk"
	eq "empty: hidden" "sketchybar --set sb-empty drawing=off" "$(cat "$VT_STATE/log")"
}

# The bar: along the bottom, as tall as the gap aerospace.toml leaves;
# sbar's blocks in sbar's order, each drawn by block; all but sb-cpu, whose
# temperature and clock Apple silicon keeps for root.
t_darwin_desktop_bar() {
	ln -s "$VT_MOCKS/_log" "$T/bin/sketchybar"
	ln -s "$VT_MOCKS/_log" "$T/bin/theme"
	# tail -r, as the BSDs have it, where GNU tail lacks it (Linux).
	if ! tail -r </dev/null >/dev/null 2>&1; then
		printf '#!/bin/sh\n[ "$1" = -r ] || exit 2\nawk "{ l[NR] = \\$0 } END { for (i = NR; i; i--) print l[i] }"\n' >"$T/bin/tail"
		chmod +x "$T/bin/tail"
	fi
	CONFIG_DIR=$REPO/.config/sketchybar "$VT_SH" "$REPO/.config/sketchybar/sketchybarrc" ||
		fail "sketchybarrc failed"
	gap=$(sed -n 's/^gaps\.outer\.bottom = \([0-9]*\).*/\1/p' "$REPO/.config/aerospace/aerospace.toml")
	[ -n "$gap" ] || fail "aerospace.toml leaves no gap"
	logged "^sketchybar --bar position=bottom height=$gap "
	# The Mac's bar leaves out the OpenBSD-only blocks.
	want=$(sed -n 's/^blocks="\(.*\)"$/\1/p' "$REPO/.local/bin/statusbar/sbar" |
	    sed -E 's/ sb-(cpu|recording|tasks|torrent|doppler|forecast|nettraf|help-icon)( |$)/\2/g')
	# Right-hand items are added right to left.
	got=$(awk '/^sketchybar / { while (match($0, /--add item sb-[a-z]+ right/)) {
		item=substr($0,RSTART,RLENGTH); sub(/^--add item /,"",item); sub(/ right$/,"",item)
		l=item " " l; $0=substr($0,RSTART+RLENGTH)
	} } END { sub(/ $/,"",l); print l }' "$VT_STATE/log")
	eq "sbar's blocks" "$want" "$got"
	for b in $got; do
		case $b in
		sb-music) seconds=5 ;;
		sb-memory|sb-internet) seconds=30 ;;
		sb-volume) seconds=0 ;;
		*) seconds=60 ;;
		esac
		logged "^sketchybar .*--add item $b right --set $b script=$REPO/.config/sketchybar/block update_freq=$seconds --subscribe $b mouse.clicked mouse.scrolled( |\$)"
		[ -x "$REPO/.local/bin/statusbar/$b" ] || fail "no block $b"
	done
	logged '^sketchybar .*--add event appearance AppleInterfaceThemeChangedNotification .* script=theme auto '
	logged '^sketchybar --update$'
	logged '^theme auto$'
	eq 'appearance before first update' 'theme auto' "$(tail -n 2 "$VT_STATE/log" | head -n 1)"
	eq 'one initialization batch plus final update' 2 "$(nlogged '^sketchybar ')"
}

# Names stay readable; duplicate names and spaces resolve to exact bundles.
t_darwin_desktop_apps() {
	ln -s "$VT_MOCKS/_log" "$T/bin/open"
	ln -s "$VT_MOCKS/_log" "$T/bin/dmenu"
	ln -s "$VT_MOCKS/_log" "$T/bin/find"
	printf '/Applications/Editor.app\n/System/Applications/Utilities/Terminal.app\n%s/Applications/My Writer.app\n%s/Applications/Editor.app\n' "$HOME" "$HOME" >"$VT_STATE/out.find"
	printf 'My Writer\n' >"$VT_STATE/out.dmenu"
	"$VT_SH" "$REPO/.config/aerospace/apps"
	logged "^open $HOME/Applications/My Writer.app\$"
	printf 'Editor (%s/Applications/Editor.app)\n' "$HOME" >"$VT_STATE/out.dmenu"
	"$VT_SH" "$REPO/.config/aerospace/apps"
	logged "^open $HOME/Applications/Editor.app\$"
	: >"$VT_STATE/log"
	printf 'unknown\n' >"$VT_STATE/out.dmenu"
	"$VT_SH" "$REPO/.config/aerospace/apps"
	notlogged '^open '
}

# Every binding has a readable action, including an Fn hint for Mac F keys.
t_darwin_desktop_help() {
	mkdir -p "$HOME/.config/aerospace"
	cp "$REPO/.config/aerospace/aerospace.toml" "$HOME/.config/aerospace/"
	printf '#!/bin/sh\ncat\n' >"$T/bin/dmenu"
	chmod +x "$T/bin/dmenu"
	got=$("$VT_SH" "$REPO/.config/aerospace/keys")
	has 'terminal action' 'Terminal in current directory' "$got"
	has 'Fn discovery' 'Caps+Fn+F1' "$got"
	has 'shifted action' 'Caps+Shift+Return' "$got"
	hasnt 'no command syntax' 'exec-and-forget' "$got"
	eq 'every binding shown' "$(grep -c '^cmd-alt-ctrl-' "$REPO/.config/aerospace/aerospace.toml")" "$(printf '%s\n' "$got" | wc -l | tr -d ' ')"
}

t_darwin_desktop_network_help() {
	for c in uname open notify-send route networksetup; do
		ln -s "$VT_MOCKS/_log" "$T/bin/$c"
	done
	echo Darwin >"$VT_STATE/out.uname"
	BLOCK_BUTTON=1 "$VT_SH" "$REPO/.local/bin/statusbar/sb-internet" >/dev/null
	logged '^open x-apple.systempreferences:com.apple.Network-Settings.extension$'
	BLOCK_BUTTON=3 "$VT_SH" "$REPO/.local/bin/statusbar/sb-internet" >/dev/null
	logged 'This does not test internet or hub reachability.'
	notlogged 'connection with quality'
}

# aerospace.toml: Super is cmd-alt-ctrl, as karabiner.json makes Caps
# Lock; each key once; none of macOS's diagnostics keys; each command one
# AeroSpace has; each script run by name one this repository has.
aerospace_commands_valid() {
	python3 -c 'import sys,tomllib
b=tomllib.load(open(sys.argv[1],"rb"))["mode"]["main"]["binding"]
for value in b.values():
    for command in value if isinstance(value,list) else [value]:
        print(command.split()[0])' "$1" >"$T/native-commands" || return 1
	while read -r c; do
		case $c in
		close|exec-and-forget|focus|fullscreen|layout|move|move-node-to-workspace|reload-config|resize|volume|workspace|workspace-back-and-forth) ;;
		*) return 1 ;;
		esac
	done <"$T/native-commands"
}

t_darwin_command_validator_rejects_bad_input() {
	printf '[mode.main.binding]\nx = "not-a-native-command"\n' >"$T/invalid.toml"
	if aerospace_commands_valid "$T/invalid.toml"; then fail 'invalid native command accepted'; fi
	printf 'not TOML at all\n' >"$T/invalid.toml"
	if aerospace_commands_valid "$T/invalid.toml" 2>/dev/null; then fail 'invalid TOML accepted'; fi
}

t_darwin_desktop_keys() {
	a=$REPO/.config/aerospace/aerospace.toml
	if command -v python3 >/dev/null 2>&1; then
		python3 -c 'import sys, tomllib; tomllib.load(open(sys.argv[1], "rb"))' "$a" ||
			fail "aerospace.toml is not TOML"
	fi
	keys=$(sed -n '/^\[mode\.main\.binding\]$/,$s/^\([a-z][A-Za-z0-9-]*\) = .*/\1/p' "$a")
	[ "$(echo $keys | wc -w)" -gt 60 ] || fail "too few bindings found"
	eq "every binding on Super" "" "$(printf '%s\n' "$keys" | grep -v '^cmd-alt-ctrl-')"
	eq "each key once" "" "$(printf '%s\n' "$keys" | sort | uniq -d)"
	for k in period comma w; do
		hasnt "Hyper+$k is macOS's" " cmd-alt-ctrl-shift-$k " " $(echo $keys) "
	done
	# The keys AeroSpace knows (its default config lists them).
	for k in $keys; do
		k=${k#cmd-alt-ctrl-}; k=${k#shift-}
		case $k in
		[a-z0-9]|f[1-9]|f1[0-2]|minus|equal|period|comma|backslash|semicolon|quote|backtick|leftSquareBracket|rightSquareBracket|space|enter|backspace|tab|pageUp|pageDown) ;;
		*) fail "unknown key $k" ;;
		esac
	done
	# Arrays contain separate native commands; parse TOML rather than guessing
	# the first command from its source spelling.
	aerospace_commands_valid "$a" || fail 'invalid AeroSpace command or TOML'
	for s in $(sed -n 's/.*aerospace\/run \([a-z][a-z0-9-]*\).*/\1/p' "$a" | sort -u); do
		case $s in mpc|sketchybar|python3) continue ;; esac
		[ -f "$REPO/.local/bin/$s" ] || [ -f "$REPO/.local/bin/statusbar/$s" ] ||
			fail "run names $s, which is not in .local/bin"
	done
	[ -x "$REPO/.config/aerospace/run" ] || fail "run is not executable"
	# The windows cwm leaves floating float here too, by the title
	# floatterm and writemode give them.
	for t in spterm spcalc spclaude write; do
		grep -q "^	{ if = '.*test %{window-title} = $t[ ']" "$a" || fail "$t does not float"
	done
	has "scratch term" "floatterm \"\$name\"" "$(cat "$REPO/.local/bin/scratch")"
	has "writemode's title" "--title=write " "$(cat "$REPO/.local/bin/writemode")"
	k=$REPO/.config/karabiner/karabiner.json
	if command -v python3 >/dev/null 2>&1; then
		python3 -m json.tool "$k" >/dev/null || fail "karabiner.json is not JSON"
	fi
	has "Caps Lock held" '"key_code": "left_control",
                                        "modifiers": ["left_command", "left_option"]' "$(cat "$k")"
	has "tapped: Escape" '"to_if_alone": [
                                    { "key_code": "escape" }' "$(cat "$k")"
}

# run: the profile first, so $TERMINAL and the rest are set.
t_darwin_desktop_run() {
	printf 'export TERMINAL=ghostty-term\n' >"$HOME/.profile"
	eq "profile read" "ghostty-term -e x" "$("$VT_SH" "$REPO/.config/aerospace/run" 'echo $TERMINAL -e x')"
	eq "words joined" "a b" "$("$VT_SH" "$REPO/.config/aerospace/run" echo a b)"
}
