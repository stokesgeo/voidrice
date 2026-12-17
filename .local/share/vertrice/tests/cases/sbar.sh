# sbar, sb-refresh and sb-show. Fake blocks under the names sbar runs, so
# the joined line is known: sb-news fails and sb-mailbox prints nothing
# (both must be left out), and sb-memory counts its runs, so each redraw
# is visible.

fakeblocks() {
	for b in sb-music:"♫ song" sb-cpu:cpu sb-volume:vol sb-battery:bat \
	    sb-internet:net sb-clock:clock; do
		printf '#!/bin/sh\necho "%s"\n' "${b#*:}" >"$T/bin/${b%%:*}"
	done
	printf '#!/bin/sh\nexit 1\n' >"$T/bin/sb-news"
	# Blocks that would show something on the mocks show nothing here.
	for b in sb-mailbox sb-group sb-recording sb-claude sb-tasks sb-torrent sb-doppler \
	    sb-forecast sb-nettraf sb-help-icon; do
		printf '#!/bin/sh\nexit 0\n' >"$T/bin/$b"
	done
	printf '#!/bin/sh\necho\n' >"$T/bin/sb-updates"
	cat >"$T/bin/sb-memory" <<'EOF'
#!/bin/sh
n=$(( $(cat "$T/memruns" 2>/dev/null || echo 0) + 1 )); echo "$n" >"$T/memruns"
echo "mem$n"
EOF
	chmod +x "$T/bin/"*
}
line() { printf '♫ song | cpu | mem%s | vol | bat | net | clock' "$1"; }
blocks() { sed -n 's/^blocks="\(.*\)"$/\1/p' "$REPO/.local/bin/statusbar/sbar"; }
logged_line() { grep -Fqx -- "$1" "$VT_STATE/log" || { printf 'FAIL: expected line: %s\n' "$1"; exit 1; }; }
draws() { [ "$(grep -c '^xsetroot' "$VT_STATE/log")" -ge "$1" ]; }
gone() { ! kill -0 "$1" 2>/dev/null; }

t_sbar_once() {
	fakeblocks
	eq "one line, failed and empty blocks left out" "$(line 1)" "$(sbar -1)"
}

t_sbar_xsetroot() {
	fakeblocks
	sbar &
	pid=$!; track "$pid"
	waitfor 3 grep -q "^xsetroot -name $(line 1)\$" "$VT_STATE/log" || fail "root name not set"
	kill "$pid"
	waitfor 2 gone "$pid" || fail "sbar did not stop"
}

# sb-refresh finds sbar by its path; the pkill mock signals only what runs
# under $T, so this sbar runs from $T/statusbar.
t_sbar_refresh() {
	fakeblocks
	mkdir -p "$T/statusbar" && cp "$REPO/.local/bin/statusbar/sbar" "$T/statusbar/sbar"
	"$VT_KSH" "$T/statusbar/sbar" &
	pid=$!; track "$pid"
	waitfor 3 draws 1 || fail "no first draw"
	# The interval is 5 s: a second draw within 2 s means USR1 woke it.
	sb-refresh
	waitfor 2 draws 2 || fail "sb-refresh did not redraw"
	logged_line "xsetroot -name $(line 2)"
	kill -0 "$pid" || fail "sbar died"
	kill "$pid"
}

# sbar -t, the bar under cwm: it turns off wrap and the cursor, then
# redraws the one line in place; sb-refresh reaches it as it reaches sbar.
t_sbar_term() {
	fakeblocks
	mkdir -p "$T/statusbar" && cp "$REPO/.local/bin/statusbar/sbar" "$T/statusbar/sbar"
	"$VT_KSH" "$T/statusbar/sbar" -t >"$T/bar.out" &
	pid=$!; track "$pid"
	# Each block is followed by a cursor position query, for clicks: the
	# first draw is whole once there is one per block (blocks draw in turn).
	want=$(blocks | wc -w | tr -d ' ')
	queries() { awk 'BEGIN { q = sprintf("%c[6n", 27) } { s = $0; while (i = index(s, q)) { n++; s = substr(s, i + 4) } } END { print n + 0 }' "$T/bar.out"; }
	waitfor 10 eval '[ "$(queries)" -ge "$want" ]' || fail "no whole first draw: $(queries) of $want blocks"
	awk 'BEGIN { q = sprintf("%c[6n", 27) }
	    { s = $0; while (i = index(s, q)) { n++; printf "%s", substr(s, 1, i - 1); s = substr(s, i + 4) } printf "%s", s }
	    END { print "\n" n > "/dev/stderr" }' "$T/bar.out" >"$T/bar.text" 2>"$T/bar.queries"
	eq "first draw" "$(printf '\033[?7l\033[?25l\033[?1000h\033[?1006h\r\033[K\033[5n%s' "$(line 1)")" "$(cat "$T/bar.text")"
	eq "a query per block" "$(blocks | wc -w | tr -d ' ')" "$(tail -n 1 "$T/bar.queries")"
	sb-refresh
	waitfor 2 grep -q mem2 "$T/bar.out" || fail "sb-refresh did not redraw the bar"
	notlogged '^xsetroot'
	kill "$pid"
	waitfor 3 gone "$pid" || fail "supervisor did not stop"
}

# A click on the bar runs the block under it with $BLOCK_BUTTON, then
# redraws. The terminal's answers come on stdin: \033[0n starts a draw,
# then where each block ends (block N before column 10N+1), then a
# wheel-up press inside sb-cpu, split across reads, and its release.
t_sbar_term_click() {
	fakeblocks
	cat >"$T/bin/sb-cpu" <<'EOF2'
#!/bin/sh
[ -n "$BLOCK_BUTTON" ] && echo "$BLOCK_BUTTON" >>"$T/clicked"
echo cpu
EOF2
	mkdir -p "$T/statusbar" && cp "$REPO/.local/bin/statusbar/sbar" "$T/statusbar/sbar"
	n=0 replies=$(printf '\033[0n') col=
	for b in $(blocks); do
		n=$((n + 1))
		replies=$replies$(printf '\033[1;%dR' $((10 * n + 1)))
		[ "$b" = sb-cpu ] && col=$((10 * n - 5))
	done
	[ -n "$col" ] || fail "sb-cpu is not in the bar"
	{
		"$VT_REAL_SLEEP" 1
		printf '%s' "$replies"
		printf '\033[<0;3;1m\033[<64;%d' "$col"
		"$VT_REAL_SLEEP" 1
		printf ';1M\033[<64;%d;1m' "$col"
		"$VT_REAL_SLEEP" 3
	} | "$VT_KSH" "$T/statusbar/sbar" -t >"$T/bar.out" &
	pid=$!; track "$pid"
	waitfor 5 test -s "$T/clicked" || fail "the click did not reach sb-cpu"
	eq "wheel up is button 4" 4 "$(cat "$T/clicked")"
	waitfor 2 grep -q '^pkill -USR1' "$VT_STATE/log" || fail "no redraw after the click"
	kill "$pid"
}

# A crash in the drawing child is logged and the bar is restarted.
t_sbar_term_recovers() {
	fakeblocks
	mkdir -p "$T/statusbar" "$T/cache" && cp "$REPO/.local/bin/statusbar/sbar" "$T/statusbar/sbar"
	export XDG_CACHE_HOME="$T/cache"
	# Start with a large log so the supervisor's trim is exercised too.
	awk 'BEGIN { for (i = 0; i < 1000; i++) { for (j = 0; j < 80; j++) printf "x"; printf "\n" } }' >"$T/cache/sbar-recovery.log"
	"$VT_KSH" "$T/statusbar/sbar" -t >"$T/bar.out" 2>"$T/bar.err" &
	pid=$!; track "$pid"
	waitfor 3 grep -q mem1 "$T/bar.out" || fail "no first draw"
	child=$("$VT_REAL_PGREP" -P "$pid" -f 'statusbar/sbar' 2>/dev/null | head -1)
	[ -n "$child" ] || fail "no supervised child"
	kill -SEGV "$child"
	waitfor 5 grep -q 'exited' "$T/cache/sbar-recovery.log" || fail "crash not logged"
	[ "$(wc -l <"$T/cache/sbar-recovery.log")" -le 110 ] || fail "log not trimmed"
	waitfor 5 grep -q mem2 "$T/bar.out" || fail "restarted child did not draw"
	kill "$pid"
	waitfor 3 gone "$pid" || fail "supervisor did not stop"
	waitfor 3 gone "$child" || fail "crashed child still present"
	notlogged '^xsetroot'
}

# Cache creation failure must not redirect the recovery log into shared /tmp.
# The bar must still restart, with no logging error on its terminal.
t_sbar_term_no_cache() {
	fakeblocks
	mkdir -p "$T/statusbar"
	cp "$REPO/.local/bin/statusbar/sbar" "$T/statusbar/sbar"
	printf 'not a directory\n' >"$T/blocked-cache"
	export XDG_CACHE_HOME="$T/blocked-cache"
	# A private fake /dev/null lets this fixture prove the fallback target
	# without ever opening a shared log, even on a regressed implementation.
	sed "s|logdir=/tmp|logdir=$T/shared|; s|log=/dev/null|log=$T/no-log|" \
		"$T/statusbar/sbar" >"$T/statusbar/isolated"
	mv "$T/statusbar/isolated" "$T/statusbar/sbar"
	chmod +x "$T/statusbar/sbar"
	mkdir "$T/shared"
	: >"$T/no-log"
	"$VT_KSH" "$T/statusbar/sbar" -t >"$T/bar.out" 2>"$T/bar.err" &
	pid=$!; track "$pid"
	waitfor 3 grep -q mem1 "$T/bar.out" || fail "no first draw"
	child=$("$VT_REAL_PGREP" -P "$pid" -f 'statusbar/sbar' 2>/dev/null | head -1)
	[ -n "$child" ] || fail "no supervised child"
	kill -KILL "$child"
	waitfor 5 grep -q mem2 "$T/bar.out" || fail "no restart without cache"
	kill "$pid"
	waitfor 3 gone "$pid" || fail "supervisor did not stop"
	[ ! -e "$T/shared/sbar-recovery.log" ] || fail "shared fallback log created"
	# ksh can report its killed job; no shell redirection failure is allowed.
	hasnt "no log open error" 'cannot create' "$(cat "$T/bar.err")"
	hasnt "no log open error" 'Not a directory' "$(cat "$T/bar.err")"
}

# The session starts the bar and cwmrc knows it: for xterm and for st, the
# instance name is one cwmrc puts in no group, the title one it ignores, and
# a bottom gap keeps windows off it.
t_sbar_cwm_bar() {
	c=$REPO/.config/cwm/cwmrc
	grep -Eq '^gap 0 [1-9][0-9]* 0 0$' "$c" || fail "cwmrc: no bottom gap"
	for t in xterm:-name:XTerm st:-n:St; do
		IFS=: read -r term opt class <<-EOF
		$t
		EOF
		x=$(grep -E "(^|then |else )$term .*-e sbar -t &" "$REPO/.config/x11/xinitrc") ||
			fail "xinitrc starts no $term bar"
		name=$(printf '%s\n' "$x" | sed -n "s/.* $opt \([^ ]*\) .*/\1/p")
		[ -n "$name" ] || fail "the $term bar has no $opt"
		has "$term title" "-T $name " "$x"
		grep -qx "autogroup 0 \"$name,$class\"" "$c" || fail "cwmrc: no autogroup 0 for $name,$class"
		grep -qx "ignore $name" "$c" || fail "cwmrc: no ignore $name"
	done
}

# The xinitrc picks the bar's terminal by $TERMINAL, then runs cwm.
t_sbar_session_start() {
	sed -n '/^if \[ "\$WM" = dwm \]/,$p' "$REPO/.config/x11/xinitrc" |
		sed 's/^[[:space:]]*"\$@" cwm.*/echo cwm/' >"$T/tail"
	grep -q '^echo cwm' "$T/tail" || fail "cannot cut the session tail from xinitrc"
	for term in xterm st; do
		: >"$VT_STATE/log"
		out=$(WM=cwm TERMINAL=$term "$VT_SH" "$T/tail")
		eq "$term: then cwm" cwm "$out"
		waitfor 2 grep -q "^$term " "$VT_STATE/log" || fail "$term: no bar started"
		notlogged "^xsetroot"
		[ "$term" = xterm ] && logged '^xterm -name vbar -T vbar -geometry 300x1\+0-0 -e sbar -t$'
	done
	logged '^st -n vbar -T vbar -g 300x1\+0-0 -e sbar -t$'
}

t_sbar_exits_without_x() {
	fakeblocks
	echo 1 >"$VT_STATE/rc.xsetroot"
	sbar >/dev/null 2>&1 &
	pid=$!; track "$pid"
	waitfor 3 gone "$pid" || fail "sbar kept running with X gone"
}

t_sb_show() {
	fakeblocks
	sb-show
	logged_line "notify-send -t 5000 $(line 1)"
}

t_sbar_real_blocks() {
	# The real blocks, on the mocks: each shows up in its place, once, and
	# nothing else does. 2026-09-29 03:25 UTC for the clock. Blocks that read
	# the host rather than the mocks (/var/db, transmission's daemon,
	# newsboat's feeds) show nothing here, whatever this host has.
	memory_fixture
	for b in sb-updates sb-torrent sb-news; do
		printf '#!/bin/sh\nexit 0\n' >"$T/bin/$b"; chmod +x "$T/bin/$b"
	done
	eq "the whole line" "🌡 52°C | 🧠6.00GiB/8.00GiB 🐌 2.00/6.00GiB | 🌅 | 🔻   0B 🔺   0B | 🔉50% | 🔋87% | 📶 71% ❎ 🔒 | 2026 Sep 29 (Tue) 🕒03:25 | ❓" \
		"$(VT_EPOCH=1790652300 sbar -1)"
}
