# shortcuts, cwmrc, and the shell files: each must parse and load.

# sc_setup: a config home holding the repository's bookmark files.
sc_setup() {
	mkdir -p "$XDG_CONFIG_HOME/shell" "$XDG_CONFIG_HOME/lf" "$XDG_CONFIG_HOME/nvim"
	ln -s "$REPO/.config/shell/bm-dirs" "$XDG_CONFIG_HOME/shell/bm-dirs"
	ln -s "$REPO/.config/shell/bm-files" "$XDG_CONFIG_HOME/shell/bm-files"
	vertrice-shortcuts || fail "bookmark generation failed"
}

t_shortcuts_source_cleanly() {
	sc_setup
	sc=$XDG_CONFIG_HOME/shell
	err=$("$VT_SH" -n "$sc/shortcutrc" 2>&1) || fail "shortcutrc does not parse: $err"
	err=$("$VT_SH" -n "$sc/shortcutenvrc" 2>&1) || fail "shortcutenvrc does not parse: $err"
	out=$("$VT_KSH" -c ". '$sc/shortcutrc' && alias cf && alias cfk" 2>&1) ||
		fail "shortcutrc does not load: $out"
	eq "dir alias and file alias" "cf='cd $XDG_CONFIG_HOME && ls -A'
cfk='vi $XDG_CONFIG_HOME/ksh/kshrc'" "$out"
	out=$("$VT_KSH" -c ". '$sc/shortcutenvrc' && echo \"\$h|\$sc|\$bf\"" 2>&1)
	eq "exported bookmarks" "$HOME|$HOME/.local/bin|$XDG_CONFIG_HOME/shell/bm-files" "$out"
	# Every bookmark, and nothing else, becomes an alias.
	n=$(cat "$REPO/.config/shell/bm-dirs" "$REPO/.config/shell/bm-files" |
		grep -Evc '^[[:space:]]*(#|$)')
	# ksh has built-in aliases of its own: count only the new ones.
	base=$("$VT_KSH" -c alias | wc -l)
	got=$("$VT_KSH" -c ". '$sc/shortcutrc'; alias" | wc -l)
	eq "one alias per bookmark" "$n" "$((got - base))"
	has "lf" "map Ccf cd \"$XDG_CONFIG_HOME\"" "$(cat "$XDG_CONFIG_HOME/lf/shortcutrc")"
	has "nvim" "cmap ;cfk $XDG_CONFIG_HOME/ksh/kshrc" "$(cat "$XDG_CONFIG_HOME/nvim/shortcuts.vim")"
	# The comment after cfb must not become part of its path.
	hasnt "comments stripped" "#" "$(grep '^cfb=' "$sc/shortcutrc")"
}

t_shortcuts_leaves_dev_null() {
	sc_setup
	notlogged '^rm-devnull'
}

# Only the paths go through eval: a backtick in a comment is not run, and a
# lone quote in a comment does not end the file early.
t_shortcuts_comments_not_evaluated() {
	mkdir -p "$XDG_CONFIG_HOME/shell" "$XDG_CONFIG_HOME/lf" "$XDG_CONFIG_HOME/nvim"
	printf '# `touch %s/ran`\nh  $HOME\n' "$T" >"$XDG_CONFIG_HOME/shell/bm-dirs"
	printf 'bf\t~/f\t# a 12" note\n' >"$XDG_CONFIG_HOME/shell/bm-files"
	vertrice-shortcuts 2>"$T/err" || fail "bookmark generation failed"
	[ ! -e "$T/ran" ] || fail "a comment ran as a command"
	eq "no errors" "" "$(cat "$T/err")"
	out=$("$VT_KSH" -c ". '$XDG_CONFIG_HOME/shell/shortcutrc' && alias h && alias bf" 2>&1)
	eq "both aliases" "h='cd $HOME && ls -A'
bf='vi ~/f'" "$out"
}

# lf's delete runs as `sh -eu` (lfrc's shellopts) with $fx the selection.
# Enter alone is the default no: nothing deleted, and no error.
t_lf_delete() {
	printf '#!/bin/sh\nexit 0\n' >"$T/bin/clear"; printf '#!/bin/sh\necho 24\n' >"$T/bin/tput"
	chmod +x "$T/bin/clear" "$T/bin/tput"
	body=$(sed -n '/^cmd delete \${{$/,/^}}$/p' "$REPO/.config/lf/lfrc" | sed '1d;$d')
	[ -n "$body" ] || fail "no delete command in lfrc"
	: >"$T/f"
	err=$(echo | fx=$T/f "$VT_SH" -eu -c "$body" 2>&1 >/dev/null)
	eq "empty answer: no error" "" "$err"
	[ -f "$T/f" ] || fail "empty answer deleted the file"
	echo y | fx=$T/f "$VT_SH" -eu -c "$body" >/dev/null 2>&1
	[ -f "$T/f" ] && fail "y did not delete"
	return 0
}

t_cwmrc_accepted() {
	[ -x "$CWM" ] || skip "no cwm binary (set CWM)"
	out=$("$CWM" -n -c "$REPO/.config/cwm/cwmrc" 2>&1) || fail "cwm -n: $out"
	eq "cwm -n is silent" "" "$out"
}

t_terminal_clipboard_x() {
	PATH=/usr/X11R6/bin:/usr/local/bin:/usr/bin:/bin
	export PATH
	for tool in python3 Xvfb xauth xrdb xterm xdotool xclip; do
		command -v "$tool" >/dev/null 2>&1 || skip "no $tool"
	done
	python3 "$REPO/.local/share/vertrice/tests/terminal-clipboard.py" "$REPO" ||
		fail "terminal clipboard interaction failed"
}

# Super+Return is voidrice's: a terminal in the focused window's folder (sd.sh).
t_cwmrc_terminal_here() {
	eq "Super+Return command" sd \
	    "$(awk '$1 == "bind-key" && $2 == "4-Return" { print $3 }' "$REPO/.config/cwm/cwmrc")"
}

t_cwmrc_function_names() {
	# cwm runs a bare word it does not know as a command, so a misspelt
	# function would pass cwm -n. Each bare word must be a function in
	# conf.c's table, or a program: in this repository or listed here.
	# Without the source, the functions are cwmrc(5)'s BIND FUNCTION LIST,
	# where group-only-[n] stands for group-only-1 to group-only-9.
	c=$CWM_SRC/conf.c
	if [ -r "$c" ]; then
		funcs=$(sed -n 's/.*FUNC_[CS]C(\([a-z0-9-]*\),.*/\1/p' "$c")
	else
		c=${CWM_MAN:-$(man -w cwmrc 2>/dev/null | head -n 1)}
		[ -r "$c" ] || c=/usr/X11R6/man/man5/cwmrc.5
		[ -r "$c" ] || skip "no cwm source or cwmrc(5) (set CWM_SRC or CWM_MAN)"
		funcs=$(awk '/^\.Sh / { on = $0 == ".Sh BIND FUNCTION LIST" }
		    on && $1 == ".It" { n = $2 == "Ic" ? $3 : $2
			if (sub(/-\[n\]$/, "-", n)) for (i = 1; i <= 9; i++) print n i
			else print n }' "$c")
	fi
	[ -n "$funcs" ] || fail "no functions found in $c"
	external="qutebrowser video xlock"
	bad=
	for w in $(awk '$1 == "bind-key" || $1 == "bind-mouse" { if ($3 !~ /^"/) print $3 }' \
	    "$REPO/.config/cwm/cwmrc"); do
		printf '%s\n' "$funcs" | grep -qx -- "$w" && continue
		[ -f "$REPO/.local/bin/$w" ] || [ -f "$REPO/.local/bin/statusbar/$w" ] ||
		    [ -x "$REPO/.local/bin/openbsd/$w" ] && continue
		case " $external " in *" $w "*) continue ;; esac
		bad="$bad $w"
	done
	eq "unknown bare words" "" "${bad# }"
}

t_parse_shell_files() {
	bad=
	for f in .config/shell/profile .config/ksh/kshrc .config/shell/aliasrc \
	    .config/x11/xinitrc .config/x11/xprofile .local/share/openbsd/root.kshrc; do
		"$VT_KSH" -n "$REPO/$f" 2>"$T/err" || bad="$bad $f($(cat "$T/err"))"
	done
	eq "parse errors" "" "${bad# }"
}

t_parse_check() {
	err=$("$VT_KSH" -n "$REPO/.local/share/vertrice/tests/check" 2>&1) || fail "check: $err"
	has "check is ksh" "#!/bin/ksh" "$(sed -n 1p "$REPO/.local/share/vertrice/tests/check")"
}

t_parse_scripts() {
	# Every sh and ksh script in bin, under the shell its first line names.
	bad=
	for f in "$REPO"/.local/bin/* "$REPO"/.local/bin/*/* "$REPO"/.local/share/openbsd/hotplug-attach; do
		[ -f "$f" ] || continue
		case $(sed -n 1p "$f") in '#!/bin/sh'*|'#!/bin/ksh'*) ;; *) continue ;; esac
		"$(interp "$f")" -n "$f" 2>"$T/err" || bad="$bad ${f#"$REPO"/}($(cat "$T/err"))"
	done
	eq "parse errors" "" "${bad# }"
}

# A home laid out like the machine's: the repository's config, read-only
# in effect (shortcuts is not run: detach is a mock), and a scratch
# ~/.local for the history file and the PATH directories.
home_setup() {
	mkdir -p "$HOME/.config" "$HOME/.local/share"
	for d in ksh shell vi x11; do ln -s "$REPO/.config/$d" "$HOME/.config/$d"; done
	# find(1) does not follow a symlinked start, so bin is a real tree.
	mkdir -p "$HOME/.local/bin/statusbar" "$HOME/.local/bin/cron" "$HOME/.local/bin/openbsd"
	ln -s "$REPO/.config/shell/profile" "$HOME/.profile"
	unset XDG_CONFIG_HOME XDG_CACHE_HOME
	# The profile picks its first directory by uname; mac (darwin-shims.sh)
	# says Darwin over this.
	printf '#!/bin/sh\necho OpenBSD\n' >"$T/bin/uname"
	chmod +x "$T/bin/uname"
}

t_profile_loads() {
	home_setup
	out=$("$VT_SH" -c '. "$HOME/.profile"; printf "%s\n" "$ENV" "$NEXINIT" "$EDITOR" "$PATH" "$BROWSER" "$TERMINAL_BROWSER"' 2>&1) ||
		fail "profile failed: $out"
	eq "ENV" "$HOME/.config/ksh/kshrc" "$(printf '%s\n' "$out" | sed -n 1p)"
	eq "NEXINIT" "source $HOME/.config/vi/exrc" "$(printf '%s\n' "$out" | sed -n 2p)"
	path=$(printf '%s\n' "$out" | sed -n 4p)
	eq "OpenBSD human browser" qutebrowser "$(printf '%s\n' "$out" | sed -n 5p)"
	eq "OpenBSD terminal browser" w3m "$(printf '%s\n' "$out" | sed -n 6p)"
	has "statusbar on PATH" ":$HOME/.local/bin/statusbar" "$path"
	# Only the openbsd folder (the dmenu wrapper) comes before base, once.
	case $path in "$HOME/.local/bin/openbsd:"*) ;; *) fail "~/.local/bin/openbsd must come first" ;; esac
	case ${path#"$HOME/.local/bin/openbsd:"} in
	"$HOME/.local/bin"*) fail "~/.local/bin must come last, after base" ;;
	*"$HOME/.local/bin/openbsd"*) fail "openbsd is on PATH twice" ;;
	esac
	logged '^detach vertrice-shortcuts$'
}

t_profile_path_repeat() {
	home_setup
	mkdir -p "$HOME/.local/bin/space dir" "$HOME/.local/bin/glob[*]"
	for system in OpenBSD Darwin; do
		printf '#!/bin/sh\necho %s\n' "$system" >"$T/bin/uname"
		out=$("$VT_SH" -c '
			. "$HOME/.profile"
			PATH=":$PATH::/custom dir:/custom dir:$HOME/.local/bin:"
			first=$PATH
			. "$HOME/.profile"
			[ "$PATH" = "$first" ] || exit 1
			mkdir -p "$HOME/.local/bin/new-helper"
			. "$HOME/.profile"
			case ":$PATH:" in *":$HOME/.local/bin/new-helper:"*) ;; *) exit 1 ;; esac
			printf "%s\n" "$PATH"
		' 2>&1) || fail "$system repeated profile: $out"
		has "$system spaces" ":$HOME/.local/bin/space dir" "$out"
		has "$system literal glob" ":$HOME/.local/bin/glob[*]" "$out"
		rmdir "$HOME/.local/bin/new-helper"
	done
}

t_kshrc_loads() {
	home_setup
	. "$HOME/.profile" >/dev/null 2>&1
	with_tty "$VT_KSH" -i -c 'type lfcd; alias cp; [[ -o vi ]] && echo vi-mode'
	out=$(tr -d '\r' <"$T/tty.out")
	has "lfcd defined" "lfcd is a function" "$out"
	has "aliasrc loaded" "cp='cp -iv'" "$out"
	has "vi mode" "vi-mode" "$out"
	hasnt "no errors" "not found" "$out"
	hasnt "no syntax errors" "syntax error" "$out"
}

# The doas aliases only where there is a doas: the X220, not the Mac,
# where "mount" through them was "doas: not found".
t_aliasrc_source() {
	mkdir -p "$HOME/.local/bin"
	cp "$REPO/.local/bin/source" "$HOME/.local/bin/source"
	printf 'export SOURCE_RELOADED=fixture\n' >"$HOME/.profile"
	out=$("$VT_KSH" -c '
		. "$REPO/.config/shell/aliasrc"
		eval source
		printf "%s\n" "$SOURCE_RELOADED"
	') || fail "source alias failed"
	eq "current shell updated" fixture "$out"
	"$VT_SH" "$HOME/.local/bin/source" >"$T/out" 2>"$T/err" &&
		fail "child-shell execution accepted"
	has "direct execution guidance" 'current shell' "$(cat "$T/err")"
	# Dotting the helper preserves the caller's positional parameters and
	# profile status. An absent profile must not terminate that caller.
	out=$("$VT_KSH" -c '
		set -- first "two words"
		. "$HOME/.local/bin/source"
		printf "%s|%s|%s\n" "$SOURCE_RELOADED" "$1" "$2"
	') || fail "sourced helper failed"
	eq "caller arguments preserved" 'fixture|first|two words' "$out"
	printf 'false\n' >"$HOME/.profile"
	"$VT_KSH" -c '. "$HOME/.local/bin/source"' && fail "profile failure hidden"
	rm "$HOME/.profile"
	out=$("$VT_KSH" -c '
		. "$HOME/.local/bin/source"
		status=$?
		printf "survived:%s\n" "$status"
	' 2>"$T/err") || fail "missing profile killed calling shell"
	eq "missing profile returns failure" 'survived:1' "$out"
	has "missing profile guidance" 'cannot read' "$(cat "$T/err")"
}

t_aliasrc_doas() {
	mkdir -p "$T/withdoas" "$T/nodoas"
	ln -s "$VT_MOCKS/doas" "$T/withdoas/doas"
	a='. "$REPO/.config/shell/aliasrc"; alias mount; alias sdn'
	eq "X220: through doas" "mount='doas mount'
sdn='doas shutdown -p now'" "$(PATH=$T/withdoas "$VT_SH" -c "$a" 2>&1)"
	hasnt "no doas: no aliases" doas "$(PATH=$T/nodoas "$VT_SH" -c "$a" 2>&1)"
}

# cp, mv, rm, mkdir aliases use only flags OpenBSD's tools take: the getopt
# strings of bin/cp/cp.c, bin/mv/mv.c, bin/rm/rm.c, bin/mkdir/mkdir.c
# (OpenBSD src, 2026).
t_aliasrc_flags() {
	bad=
	for pair in cp:HLPRafiprv mv:ifv rm:dfiPRrv mkdir:pm; do
		c=${pair%%:*} ok=${pair#*:}
		a=$(sed -n "s/^[[:space:]]*$c=\"$c \(-[A-Za-z]*\)\".*/\1/p" "$REPO/.config/shell/aliasrc")
		a=${a#-}
		[ -n "$a" ] || continue
		rest=$(printf '%s' "$a" | tr -d "$ok")
		[ -z "$rest" ] || bad="$bad $c:-$rest"
	done
	eq "flags OpenBSD lacks" "" "${bad# }"
	grep -q '^[[:space:]]*rm="rm -v"' "$REPO/.config/shell/aliasrc" || fail "rm -v alias missing"
	grep -q 'YT=' "$REPO/.config/shell/aliasrc" && fail "YT (youtube-viewer, no port) is back"
	return 0
}

# xprofile's autostart loop, run alone on the mocks: each program starts
# once, and no compositor (xterm has no transparency to show).
t_xprofile_autostart() {
	sed -n '/^autostart=/,/^done/p' "$REPO/.config/x11/xprofile" >"$T/block"
	grep -q '^done' "$T/block" || fail "no autostart loop in xprofile"
	for p in mpd dunst unclutter xcompmgr picom; do
		printf '#!/bin/sh\necho "%s $*" >>"$VT_STATE/log"\n' "$p" >"$T/bin/$p"
	done
	chmod +x "$T/bin/"*
	printf '#!/bin/sh\nexit 1\n' >"$T/bin/pgrep"; chmod +x "$T/bin/pgrep"
	"$VT_SH" "$T/block"; wait
	for p in mpd dunst unclutter; do
		waitfor 2 grep -q "^$p" "$VT_STATE/log" || fail "autostart did not record $p"
	done
	logged '^mpd'; logged '^dunst'
	notlogged '^(xcompmgr|picom)'
}

# pizauth holds Outlook's sign-in: xprofile starts it once mail add has
# written its configuration, and not before.
t_xprofile_starts_pizauth_once_outlook_is_added() {
	grep 'pizauth server' "$REPO/.config/x11/xprofile" >"$T/block" || fail "xprofile does not start pizauth"
	printf '#!/bin/sh\necho "pizauth $*" >>"$VT_STATE/log"\n' >"$T/bin/pizauth"; chmod +x "$T/bin/pizauth"
	XDG_CONFIG_HOME=$T/config "$VT_SH" "$T/block"
	notlogged '^pizauth'
	mkdir -p "$T/config" && : >"$T/config/pizauth.conf"
	XDG_CONFIG_HOME=$T/config "$VT_SH" "$T/block"
	logged '^pizauth server$'
}

t_xprofile_idle_lock() {
	sed -n '/^pgrep -x xidle /p' "$REPO/.config/x11/xprofile" >"$T/block"
	printf '#!/bin/sh\nexit 1\n' >"$T/bin/pgrep"
	printf '#!/bin/sh\nprintf "%%s\\n" "$*" >"$T/lock-args"\n' >"$T/bin/xidle"
	chmod +x "$T/bin/pgrep" "$T/bin/xidle"
	"$VT_SH" "$T/block"
	waitfor 2 grep -qx -- '-no -timeout 1800 -program /usr/X11R6/bin/xlock -lockdelay 0' "$T/lock-args" ||
		fail "xidle must disable hot corners and lock without grace after 30 minutes"
}

# xprofile's DPI block on fixed xrandr outputs: the screen's pixel density
# picks 96 or a half step, placeholder sizes and bad overrides fall back to 96.
t_xprofile_dpi() {
	sed -n '/^dpi=/,/^case \$dpi in/p' "$REPO/.config/x11/xprofile" >"$T/block"
	grep -q '^case' "$T/block" || fail "no DPI block in xprofile"
	echo 'echo "$dpi"' >>"$T/block"
	printf '#!/bin/sh\ncat "$T/xrandr.out"\n' >"$T/bin/xrandr"; chmod +x "$T/bin/xrandr"
	dpi_for() {	# $1 = expected, $2 = what, then xrandr --current lines
		want=$1 what=$2; shift 2
		printf '%s\n' "$@" >"$T/xrandr.out"
		eq "$what" "$want" "$(T=$T "$VT_SH" "$T/block")"
	}
	dpi_for 192 "X210AI 13.3in 2560x1600" \
	    'eDP-1 connected primary 2560x1600+0+0 (normal left inverted right x axis y axis) 288mm x 180mm'
	dpi_for 192 "the same panel rotated" \
	    'eDP-1 connected primary 1600x2560+0+0 left (normal left inverted right x axis y axis) 288mm x 180mm'
	dpi_for 96 "X220 12.5in 1366x768" \
	    'LVDS-1 connected primary 1366x768+0+0 (normal left inverted right x axis y axis) 277mm x 156mm'
	dpi_for 96 "15.6in 1080p" \
	    'eDP-1 connected 1920x1080+0+0 (normal left inverted right x axis y axis) 344mm x 194mm'
	dpi_for 144 "13.3in 1080p" \
	    'eDP-1 connected 1920x1080+0+0 (normal left inverted right x axis y axis) 294mm x 165mm'
	dpi_for 96 "a TV's 160x90 placeholder" \
	    'HDMI-1 connected primary 1920x1080+0+0 (normal left inverted right x axis y axis) 160mm x 90mm'
	dpi_for 96 "no size" \
	    'VGA-1 connected 1024x768+0+0 (normal left inverted right x axis y axis) 0mm x 0mm'
	dpi_for 96 "nothing connected" 'Screen 0: minimum 320 x 200, current 1024 x 768, maximum 16384 x 16384'
	VERTRICE_DPI=144 dpi_for 144 "override" 'eDP-1 connected 2560x1600+0+0 (normal) 288mm x 180mm'
	VERTRICE_DPI=2x dpi_for 96 "a bad override" 'eDP-1 connected 2560x1600+0+0 (normal) 288mm x 180mm'
	VERTRICE_DPI=144.5 dpi_for 96 "a fractional override" 'eDP-1 connected 2560x1600+0+0 (normal) 288mm x 180mm'
}

# xinitrc's cwmrc block: at 96 dpi cwm reads cwmrc itself; at another DPI a
# copy whose bar gap is scaled, and nothing else changed.
t_xinitrc_cwm_gap() {
	awk '/^\t# cwmrc.s gap leaves/ { on = 1 } on && /cwm-autotile/ { exit } on' \
	    "$REPO/.config/x11/xinitrc" >"$T/block"
	grep -q 'cwmrc=' "$T/block" || fail "no cwmrc block in xinitrc"
	echo 'echo "$cwmrc"' >>"$T/block"
	mkdir -p "$XDG_CONFIG_HOME/cwm" "$XDG_CACHE_HOME"
	cp "$REPO/.config/cwm/cwmrc" "$XDG_CONFIG_HOME/cwm/cwmrc"
	eq "96 dpi uses cwmrc" "$XDG_CONFIG_HOME/cwm/cwmrc" "$(dpi=96 "$VT_SH" "$T/block")"
	eq "192 dpi uses the copy" "$XDG_CACHE_HOME/cwmrc" "$(dpi=192 "$VT_SH" "$T/block")"
	eq "gap doubled" "gap 0 44 0 0" "$(grep '^gap ' "$XDG_CACHE_HOME/cwmrc")"
	eq "only the gap differs" 1 "$(diff "$XDG_CONFIG_HOME/cwm/cwmrc" "$XDG_CACHE_HOME/cwmrc" | grep -c '^>')"
}

# xinitrc's session-env block, run alone (the rest starts X programs):
# the file it writes is private and gives a cron job the bus and display.
t_xinitrc_session_env() {
	awk '/^# Cron jobs read/ { on = 1 } on && /^$/ { exit } on' \
		"$REPO/.config/x11/xinitrc" >"$T/block"
	grep -q session-env "$T/block" || fail "no session-env block in xinitrc"
	DBUS_SESSION_BUS_ADDRESS='unix:path=/tmp/dbus-AbC,guid=123' DISPLAY=:0 \
		"$VT_SH" "$T/block" || fail "block failed"
	f=$XDG_CACHE_HOME/session-env
	eq "private" "-rw-------" "$(ls -l "$f" | cut -c1-10)"
	got=$(env -i HOME="$HOME" "$VT_SH" -c ". '$f'; echo \"\$DBUS_SESSION_BUS_ADDRESS \$DISPLAY\"")
	eq "a cron job gets the session" "unix:path=/tmp/dbus-AbC,guid=123 :0" "$got"
}

t_zathura_native_defaults() {
	# OpenBSD 0.5.14 rejects these inherited options; both page gaps default to 1.
	if grep -Eq '^set (sandbox|page-padding)[[:space:]]' "$REPO/.config/zathura/zathurarc"; then
		fail "unsupported PDF-viewer setting"
	fi
}

# As in voidrice, a save strips trailing whitespace and blank lines at the
# end; a file without a final newline still gets none.
t_nvim_save_strips_whitespace() {
	[ -n "$VT_REAL_NVIM" ] || skip "no native nvim"
	mkdir -p "$XDG_CONFIG_HOME/nvim/autoload"
	# Keep this a config test: no network or third-party plugin execution.
	cat >"$XDG_CONFIG_HOME/nvim/autoload/plug.vim" <<'EOF'
function! plug#begin(...)
  command! -nargs=+ Plug call len([])
endfunction
function! plug#end()
endfunction
EOF
	printf 'First line  \nSecond line\n\n\n' >"$T/prose.md"
	"$VT_REAL_NVIM" --headless -n -i NONE -u "$REPO/.config/nvim/init.vim" \
		"$T/prose.md" -c wq >"$T/nvim.out" 2>&1 || fail "nvim startup/save failed: $(cat "$T/nvim.out")"
	eq "stripped" "$(printf 'First line\nSecond line\n.')" "$(cat "$T/prose.md"; echo .)"
	printf 'First line  \nLast line\t' >"$T/noeol.md"
	"$VT_REAL_NVIM" --headless -n -i NONE -u "$REPO/.config/nvim/init.vim" \
		"$T/noeol.md" -c wq >"$T/noeol.out" 2>&1 || fail "nvim no-EOL save failed"
	eq "no final newline added" "$(printf 'First line\nLast line.')" "$(cat "$T/noeol.md"; echo .)"
}

t_nvim_loads_generated_shortcuts() {
	[ -n "$VT_REAL_NVIM" ] || skip 'no native nvim'
	mkdir -p "$XDG_CONFIG_HOME/nvim/autoload"
	cat >"$XDG_CONFIG_HOME/nvim/autoload/plug.vim" <<'EOF'
function! plug#begin(...)
  command! -nargs=+ Plug call len([])
endfunction
function! plug#end()
endfunction
EOF
	echo 'let g:vertrice_fixture_shortcuts = 1' >"$XDG_CONFIG_HOME/nvim/shortcuts.vim"
	"$VT_REAL_NVIM" --headless -n -i NONE -u "$REPO/.config/nvim/init.vim" \
	    -c 'if !get(g:, "vertrice_fixture_shortcuts", 0) | cquit | endif' \
	    -c qa >"$T/nvim.out" 2>&1 || fail "generated shortcuts were not sourced: $(cat "$T/nvim.out")"
}

t_xprofile_initial_palette() {
	sed -n '/^# Set the palette before/,$p' "$REPO/.config/x11/xprofile" >"$T/palette"
	grep -q 'theme auto' "$T/palette" || fail "no initial palette before the clock"
	cat >"$T/bin/theme" <<'EOF'
#!/bin/sh
echo "theme $*" >>"$VT_STATE/log"
EOF
	chmod +x "$T/bin/theme"
	PALETTE= "$VT_SH" -c '. "$1"; wait' sh "$T/palette"
	eq "initial palette then clock" "$(printf 'theme auto\ntheme clock')" "$(cat "$VT_STATE/log")"
	: >"$VT_STATE/log"
	PALETTE=wal "$VT_SH" -c '. "$1"; wait' sh "$T/palette"
	eq "wal is not overwritten" 'theme clock' "$(cat "$VT_STATE/log")"
}

t_xinitrc_session_cleanup() {
	mkdir -p "$XDG_CONFIG_HOME/x11"
	cat >"$XDG_CONFIG_HOME/x11/xprofile" <<'EOF'
"$VT_REAL_SLEEP" 30 & themepid=$!
echo "$themepid" >>"$VT_STATE/session.pids"
"$VT_REAL_SLEEP" 30 & hotplugpid=$!
echo "$hotplugpid" >>"$VT_STATE/session.pids"
EOF
	printf '#!/bin/sh\nexit 0\n' >"$T/bin/dbus-launch"
	printf '#!/bin/sh\nexit 0\n' >"$T/bin/cwm"
	cat >"$T/bin/xterm" <<'EOF'
#!/bin/sh
echo $$ >>"$VT_STATE/session.pids"
exec "$VT_REAL_SLEEP" 30
EOF
	chmod +x "$T/bin/dbus-launch" "$T/bin/cwm" "$T/bin/xterm"
	SSH_AUTH_SOCK=fixture WM=cwm TERMINAL=xterm "$VT_SH" \
		"$REPO/.config/x11/xinitrc" >"$T/session.out" 2>&1
	for pid in $(cat "$VT_STATE/session.pids"); do track "$pid"; done
	for pid in $(cat "$VT_STATE/session.pids"); do
		waitfor 2 gone "$pid" || fail "session job $pid survived window manager exit"
	done
}

# lf's bulkrename: the selection, by name, in $EDITOR. A file left out of
# the selection stays out of the list.
t_lf_bulkrename() {
	printf '#!/bin/sh\nexit 0\n' >"$T/bin/lf"; chmod +x "$T/bin/lf"
	printf '#!/bin/sh\nprintf "x\\nc\\n" >"$1"\n' >"$T/ed"; chmod +x "$T/ed"
	body=$(sed -n '/^cmd bulkrename \${{$/,/^}}$/p' "$REPO/.config/lf/lfrc" | sed '1d;$d')
	[ -n "$body" ] || fail "no bulkrename command in lfrc"
	mkdir "$T/d" && cd "$T/d" || fail "no dir"
	: >"a b"; : >c; : >z
	fs="$T/d/a b
$T/d/c" EDITOR=$T/ed id=1 "$VT_SH" -eu -c "IFS='
'; $body" || fail "bulkrename failed"
	[ -e x ] && [ ! -e "a b" ] || fail "a b not renamed: $(ls)"
	[ -e c ] && [ -e z ] || fail "c or z moved: $(ls)"
}

t_remaps_physical_caps() {
	for cmd in xset setxkbmap pkill xcape xdotool xinput; do
		printf '#!/bin/sh\nprintf "%%s" "${0##*/}" >>"$T/argv"\nfor arg; do printf " <%%s>" "$arg" >>"$T/argv"; done\nprintf "\\n" >>"$T/argv"\n' >"$T/bin/$cmd"
		chmod +x "$T/bin/$cmd"
	done
	"$VT_SH" "$REPO/.local/bin/remaps" || fail 'remaps failed'
	grep -Fxq 'xcape <-e> <#66=Escape>' "$T/argv" || fail 'Escape must use physical Caps only'
	grep -Fxq 'setxkbmap <-option> <caps:super,altwin:menu_win>' "$T/argv" || fail 'Super mappings changed'
	grep -Fxq 'pkill <-x> <xcape>' "$T/argv" || fail 'old xcape not stopped'
}
