# Fetches through base ftp(1) (mock/ftp), pauseallmpv through base nc(1)
# (mock/nc), and the base-tool fallbacks of setbg and lf's scope.

# stat -f %Sm -t FMT FILE, as BSD stat: the file's time is now. The blocks
# refetch when the date differs, so a file just written counts as fresh.
fx_stat() {
	# Use this case's lock namespace, never the running desktop's /tmp locks.
	for _fetch in sb-forecast sb-moonphase sb-iplocate sb-price; do
		# The copy reads the files shipped beside the original.
		derived ".local/bin/statusbar/$_fetch" "bin/$_fetch" \
		    "s|lock=/tmp/|lock=$T/|g; s|\$(dirname \"\$0\")/\.\./\.\./share|$REPO/.local/share|g" >/dev/null
	done
	cat >"$T/bin/stat" <<'EOF'
#!/bin/sh
for f; do :; done
[ -e "$f" ] || exit 1
fmt=; while [ $# -gt 0 ]; do [ "$1" = -t ] && fmt=$2; shift; done
date "+$fmt"
EOF
	printf '#!/bin/sh\nexit 0\n' >"$T/bin/route"
	chmod +x "$T/bin/stat" "$T/bin/route"
}

t_fetch_weath() {
	printf 'Weather report: Paris\n\nsunny\n' | fx out.ftp
	out=$(weath Paris 2>&1) || fail "weath failed: $out"
	logged '^ftp -MV -w 5 -U curl -o - https://wttr\.is/Paris\?F$'
	has "report shown" "sunny" "$out"
	echo 1 >"$VT_STATE/rc.ftp"
	out=$(weath Paris 2>&1); rc=$?
	eq "fetch fails: exit 1" 1 "$rc"
	has "says so" "Failed to get weather forecast!" "$out"
	hasnt "ftp's own error kept out" "404" "$out"
}

t_fetch_sb_forecast() {
	fx_stat
	# Lines 13 and 16 are what the block reads: lows and highs, rain.
	{ for i in 1 2 3 4 5 6 7 8 9 10 11 12; do echo "line $i"; done
	  echo "m+3 m+9 m12"; echo; echo; echo "rain 20% 70% 5%"; } | fx out.ftp
	out=$(LOCATION=Paris BLOCK_BUTTON=2 sb-forecast)
	logged '^ftp -MV -U curl -o .*/weatherreport https://wttr\.in/Paris$'
	eq "block" "☔70% 🥶3° 🌞12°" "$(printf '%s\n' "$out" | sed -n 1p)"
}

t_fetch_sb_moonphase() {
	fx_stat
	mkdir -p "$HOME/.local/share"
	echo 🌔 | fx out.ftp
	eq "first run: empty while it fetches" "" "$(sb-moonphase)"
	waitfor 5 test -s "$HOME/.local/share/moonphase" || fail "never fetched"
	logged '^ftp -MV -U curl -o .*/moonphase https://wttr\.in/\?format=%m$'
	eq "phase" "🌔" "$(sb-moonphase)"
}

# sb-iplocate keeps the address an hour. With none, it prints nothing:
# not the first flag in the emoji file.
t_fetch_sb_iplocate() {
	fx_stat
	printf '#!/bin/sh\necho "geoiplookup $*" >>"$VT_STATE/log"\necho "GeoIP Country Edition: NL, Netherlands"\n' >"$T/bin/geoiplookup"
	chmod +x "$T/bin/geoiplookup"
	ipfile=$XDG_CACHE_HOME/iplocate lock=$T/sb-iplocate-$(id -u).lock
	export VT_SLEEP=0.1
	echo 1 >"$VT_STATE/rc.ftp"
	eq "no address: nothing" "" "$(sb-iplocate)"
	rm "$VT_STATE/rc.ftp"; echo 192.0.2.1 | fx out.ftp
	# The address first: the fetcher may not have made its lock yet.
	waitfor 5 test -s "$ipfile" || fail "no address fetched"
	waitfor 5 test ! -d "$lock" || fail "the fetch never ended"
	eq "address kept" 192.0.2.1 "$(cat "$ipfile")"
	eq "block" "🇳🇱 Netherlands" "$(sb-iplocate)"
	logged '^geoiplookup 192\.0\.2\.1$'
	n=$(nlogged '^ftp ')
	eq "again, fresh: still there" "🇳🇱 Netherlands" "$(sb-iplocate)"
	eq "fresh: no fetch" "$n" "$(nlogged '^ftp ')"
	touch -t 200001010000 "$ipfile"
	eq "over an hour old: empty while it fetches" "" "$(sb-iplocate)"
	refetched() { [ "$(nlogged '^ftp ')" -gt "$n" ]; }
	waitfor 5 refetched || fail "an old address was not fetched again"
	waitfor 5 test ! -d "$lock" || fail "the fetch never ended"
	return 0
}

# Offline, a block with a stale cache starts a fetcher that retries until
# the net is back. The block itself must return at once: $(block) and sbar's
# pipe wait for every holder of their stdout, so a fetcher that keeps it
# hangs the bar until the fetch ends. Then the net comes back and the
# fetcher ends by itself.
offline_returns() {	# NAME LOCK BLOCK [ARG...]
	_b=$1 _lock=$2; shift 2
	fx_stat
	printf '#!/bin/sh\n[ -e "$T/online" ]\n' >"$T/bin/route"; chmod +x "$T/bin/route"
	mkdir -p "$HOME/.local/share"
	export VT_SLEEP=0.1
	( out=$("$@" 2>/dev/null); echo "[$out]" >"$T/$_b.out" ) &
	waitfor 3 test -s "$T/$_b.out"; _done=$?
	: >"$T/online"	# let the fetcher end, so no lock is left behind
	waitfor 20 test ! -d "$_lock" || fail "$_b: the fetch never ended"
	[ "$_done" -eq 0 ] || fail "$_b: \$($_b) waited on its background fetch"
	eq "$_b prints an empty line" "[]" "$(cat "$T/$_b.out")"
}
t_fetch_offline_forecast() {
	offline_returns sb-forecast "$T/sb-forecast-$(id -u).lock" sb-forecast
}
t_fetch_offline_moonphase() {
	offline_returns sb-moonphase "$T/sb-moonphase-$(id -u).lock" sb-moonphase
}
t_fetch_offline_price() {
	offline_returns sb-price "$T/sb-price-$(id -u).lock" sb-price btc-usd Bitcoin B 24
}

t_fetch_sb_price() {
	fx_stat
	echo 61234.567 | fx out.ftp
	out=$(BLOCK_BUTTON=2 sb-price btc-usd Bitcoin B)
	logged '^ftp -MV -U curl -o .*/crypto-prices/btc-usd https://usd\.rate\.sx/1btc$'
	logged '^ftp -MV -U curl -o .*/crypto-prices/btc-usd-chart https://usd\.rate\.sx/btc@14d$'
	eq "price" 'B$61234.57' "$out"
	# sbar joins the blocks' lines: the price must end its line.
	eq "ends its line" 'B$61234.57 next' \
		"$({ sb-price btc-usd Bitcoin B; echo next; } | grep . | paste -sd ' ' -)"
}

t_fetch_sb_ticker() {
	fx_stat
	printf '  ^GSPC \033[32m0.09\033[0m\n  ^DJI \033[31m-1.88\033[0m\n' | fx out.ftp
	out=$(BLOCK_BUTTON=2 sb-ticker)
	logged '^ftp -MV -w 10 -U curl -o .*/stock-prices https://terminal-stocks\.dev/\^GSPC,\^DJI,\^IXIC$'
	eq "one change per ticker, in order" "^GSPC: 0.09%
^DJI: -1.88%
^IXIC: %" "$out"
	eq "fresh file: fetched once" 1 "$(nlogged '^ftp ')"
	echo 1 >"$VT_STATE/rc.ftp"
	BLOCK_BUTTON=2 sb-ticker >/dev/null
	[ -e "$XDG_CACHE_HOME/stock-prices" ] && fail "failed fetch left the price file"
	# First run, no click: it fetches.
	rm "$VT_STATE/rc.ftp"; : >"$VT_STATE/log"
	sb-ticker >/dev/null
	eq "first run: fetched" 1 "$(nlogged '^ftp ')"
	[ -s "$XDG_CACHE_HOME/stock-prices" ] || fail "first run: no price file"
	return 0
}

t_fetch_getbib() {
	mkdir -p "$HOME/latex"; : >"$HOME/latex/uni.bib"
	echo '@article{Smith_2020, title={A}, DOI={10.1000/xyz}, author={B} }' | fx out.ftp
	out=$(getbib doi:10.1000/xyz 2>&1)
	logged '^ftp -MV -o - https://api\.crossref\.org/works/10\.1000/xyz/transform/application/x-bibtex$'
	has "added" "Added bibtex entry for DOI: 10.1000/xyz" "$out"
	has "entry written" "@article{smith20," "$(cat "$HOME/latex/uni.bib")"
	echo 1 >"$VT_STATE/rc.ftp"
	out=$(getbib doi:10.1000/abc 2>&1)
	has "HTTP error: no entry" "Failed to fetch bibtex entry for DOI: 10.1000/abc" "$out"
}

# getbib's DOI filter under a sed that takes only what OpenBSD sed takes. On
# a GNU host the guard runs GNU sed with --posix, which refuses GNU-only
# commands such as T (upstream's "T; q"); OpenBSD sed has no T at all
# (usr.bin/sed/compile.c). The PDF's metadata has two DOIs: the first wins.
t_fetch_getbib_posix_sed() {
	realsed=$(PATH=$syspath command -v sed)
	if "$realsed" --version 2>/dev/null | grep -q GNU; then
		printf '#!/bin/sh\nexec %s --posix "$@"\n' "$realsed" >"$T/bin/sed"
	else
		printf '#!/bin/sh\nexec %s "$@"\n' "$realsed" >"$T/bin/sed"
	fi
	printf '#!/bin/sh\nprintf "Title: x\\nSubject: doi:10.1000/first\\nKeywords: DOI 10.1000/second\\n"\n' >"$T/bin/pdfinfo"
	# find: OpenBSD's has no -quit (usr.bin/find/option.c); GNU's does.
	realfind=$(PATH=$syspath command -v find)
	printf '#!/bin/sh\nfor a; do [ "$a" = -quit ] && { echo "find: -quit: unknown primary" >&2; exit 1; }; done\nexec %s "$@"\n' "$realfind" >"$T/bin/find"
	chmod +x "$T/bin/sed" "$T/bin/pdfinfo" "$T/bin/find"
	echo x | sed -n 's/x/y/p; T; q' >/dev/null 2>&1 &&
		fail "the guard sed took GNU's T: the case would prove nothing"
	# No ~/latex/uni.bib: getbib finds a .bib file under $HOME.
	mkdir -p "$HOME/refs"; : >"$HOME/refs/mine.bib"; : >"$T/paper.pdf"
	echo '@article{A_2020, DOI={10.1000/first} }' | fx out.ftp
	out=$(getbib "$T/paper.pdf" 2>&1)
	logged '^ftp -MV -o - https://api\.crossref\.org/works/10\.1000/first/transform/application/x-bibtex$'
	notlogged 'second'
	has "added" "Added bibtex entry for DOI: 10.1000/first" "$out"
	has "written to the .bib file found" "@article{a20," "$(cat "$HOME/refs/mine.bib")"
}

t_fetch_rssget() {
	printf '<link rel="alternate" type="application/rss+xml" href="/feed.xml">\n' | fx out.ftp
	out=$(rssget https://example.com/blog/post news)
	logged '^ftp -MV -o - https://example\.com/blog/post$'
	eq "feed from the page" "https://example.com/feed.xml news" "$out"
	printf '<script>{"rssUrl":"https://www.youtube.com/feeds/videos.xml?channel_id=UC1","x":1}</script>\n' | fx out.ftp
	eq "youtube /c/ page" "https://www.youtube.com/feeds/videos.xml?channel_id=UC1 " \
		"$(rssget https://www.youtube.com/c/someone)"
	[ -e "$T/tmp_rssget_yt" ] && fail "left a temporary file behind"
	return 0
}

# rssadd takes a downloaded feed: the whole self link is added, exit 0.
t_fetch_rssadd_file() {
	mkdir -p "$XDG_CONFIG_HOME/newsboat"; : >"$XDG_CONFIG_HOME/newsboat/urls"
	printf '<feed><link href="https://example.org/feed.xml" rel="self" type="application/atom+xml"/></feed>\n' >feed.xml
	rssadd feed.xml; eq "exit status" 0 "$?"
	eq "urls" "https://example.org/feed.xml" "$(cat "$XDG_CONFIG_HOME/newsboat/urls")"
	logged '^notify-send RSS feed added\.$'
}

t_fetch_peertubetorrent() {
	printf '#!/bin/sh\necho "transadd $*" >>"$VT_STATE/log"\n' >"$T/bin/transadd"
	chmod +x "$T/bin/transadd"
	t=https://tube.example/download/torrents/0b1c2d3e-4f50-6172-8394-a5b6c7d8e9f0-480.torrent
	printf '{"files":[{"torrentUrl":"%s"}]}\n' "$t" | fx out.ftp
	peertubetorrent https://tube.example/w/abc123 480
	logged '^ftp -MV -o - https://tube\.example/api/v1/videos/abc123$'
	logged "^transadd $t\$"
}

t_fetch_linkhandler_image() {
	printf '#!/bin/sh\necho "nsxiv $*" >>"$VT_STATE/log"\n' >"$T/bin/nsxiv"
	chmod +x "$T/bin/nsxiv"
	name=vt-fetch-$$.png
	linkhandler "https://example.com/$name"
	waitfor 5 grep -q '^nsxiv ' "$VT_STATE/log" || fail "nsxiv never ran"
	f=$(sed -n 's/^nsxiv -a //p' "$VT_STATE/log")
	"$VT_REAL_RM" -rf "${f%/*}"
	# The file lands in a private mktemp directory (desktop.sh checks that),
	# in mktemp's own place: /tmp on OpenBSD, not on the Mac.
	tmp=$(dirname "$(mktemp -u)")
	logged "^ftp -MV -o $tmp/[^/]+/$name https://example\.com/$name\$"
	eq "nsxiv opens what ftp wrote" "$name" "${f##*/}"
}

t_fetch_pauseallmpv() {
	command -v python3 >/dev/null 2>&1 || skip "no python3 to make a Unix socket"
	# The sockets are in the cache directory the mpvSockets script uses.
	d=$XDG_CACHE_HOME/mpvSockets
	mkdir "$d"
	for s in 111 222; do
		python3 -c 'import socket,sys; socket.socket(socket.AF_UNIX).bind(sys.argv[1])' "$d/$s"
	done
	: >"$d/not-a-socket"
	pauseallmpv
	eq "one nc per socket" 2 "$(nlogged '^nc ')"
	logged "^nc -NU -w 1 $d/111\$"
	logged "^nc -NU -w 1 $d/222\$"
	notlogged 'not-a-socket'
	eq "pause sent to each" 2 "$(nlogged '^nc< \{ "command": \["set_property", "pause", true\] \}$')"
	"$VT_REAL_RM" -r "$d"
	pauseallmpv || fail "no sockets: failed"
	eq "no sockets: no nc" 2 "$(nlogged '^nc ')"
	# The script and pauseallmpv agree on the directory; nothing is in /tmp.
	lua=$REPO/.config/mpv/scripts/mpvSockets.lua
	grep -q '"XDG_CACHE_HOME"' "$lua" && grep -q '"mpvSockets"' "$lua" ||
		fail "mpvSockets.lua does not use the cache directory"
	grep -rq '/tmp/mpvSockets' "$REPO/.local/bin" "$REPO/.config" &&
		fail "something still reads /tmp/mpvSockets"
	[ -e "$REPO/.gitmodules" ] && fail ".gitmodules is back"
	return 0
}

t_fetch_setbg() {
	printf '#!/bin/sh\necho "xwallpaper $*" >>"$VT_STATE/log"\n' >"$T/bin/xwallpaper"
	chmod +x "$T/bin/xwallpaper"
	setbg -s
	# No saved choice: the system's default picture, shipped beside setbg.
	case $VT_HOST in
	OpenBSD) logged '^xwallpaper --maximize .*/share/vertrice/KEYS\.png$' ;;
	*) logged '^xwallpaper --zoom .*/share/thiemeyer_road_to_samarkand\.jpg$' ;;
	esac
}

# scope runs under set -C; ksh then refuses ">/dev/null" when /dev/null is
# a regular file (seen on a broken Linux host). There, point the
# redirections at a scratch file.
scope_path() {
	if [ -c /dev/null ]; then printf '%s\n' "$REPO/.config/lf/scope"
	else derived .config/lf/scope scope "s|/dev/null|$T/null|g"; fi
}

# textfile: file(1) answers as OpenBSD's does for a text file; the host's
# may not (the Mac's -i is not the MIME type).
textfile() {
	printf '#!/bin/sh\necho "text/plain; charset=us-ascii"\n' >"$T/bin/file"
	chmod +x "$T/bin/file"
}

t_fetch_scope_no_highlight() {
	command -v highlight >/dev/null 2>&1 && skip "this host has highlight"
	scope=$(scope_path)
	textfile
	printf 'one\ntwo\nthree\nfour\n' >"$T/notes.txt"
	eq "first screenful" "one
two
three" "$("$VT_SH" "$scope" "$T/notes.txt" 80 3 0 0)"
}

# A man page's source: rendered, as mandoc does it. OpenBSD's man reads its
# arguments as names to search for, never as files (usr.bin/mandoc/main.c).
t_fetch_scope_troff() {
	command -v mandoc >/dev/null 2>&1 || skip "no mandoc"
	scope=$(scope_path)
	# What File::MimeInfo calls a man page by its name (*.[1-9], *.man).
	printf '#!/bin/sh\necho application/x-troff-man\n' >"$T/bin/mimetype"
	chmod +x "$T/bin/mimetype"
	# man as OpenBSD's: the host's may read a path as a file.
	printf '#!/bin/sh\nfor a; do echo "man: No entry for $a in the manual." >&2; done\nexit 1\n' >"$T/bin/man"
	chmod +x "$T/bin/man"
	printf '.Dd $Mdocdate$\n.Dt VTX 1\n.Os\n.Sh NAME\n.Nm vtx\n.Nd a test page\n' >"$T/vtx.1"
	has "the page rendered" "vtx - a test page" "$("$VT_SH" "$scope" "$T/vtx.1" 80 30 0 0 2>&1)"
}

# Perl, TOML and YAML sources are text, though File::MimeInfo files them
# under application/ (mock/mimetype answers as it does): shown, cut to $3.
t_fetch_scope_application_text() {
	scope=$(scope_path)
	printf '#!/bin/sh\nexit 1\n' >"$T/bin/highlight"
	chmod +x "$T/bin/highlight"
	for f in tool.pl conf.toml conf.yaml; do
		printf '%s one\n%s two\n%s three\n' "$f" "$f" "$f" >"$T/$f"
		eq "$f shown" "$f one
$f two" "$("$VT_SH" "$scope" "$T/$f" 80 2 0 0)"
	done
}

# With highlight: coloured (ANSI), plain for an unknown syntax, cut to
# the pane's height ($3). lf passes file, width, height, x, y.
t_fetch_scope_highlight() {
	scope=$(scope_path)
	printf '#!/bin/sh\necho "highlight $*" >>"$VT_STATE/log"\nprintf "1\\n2\\n3\\n4\\n5\\n"\n' >"$T/bin/highlight"
	chmod +x "$T/bin/highlight"
	textfile
	printf 'one\n' >"$T/notes.txt"
	out=$("$VT_SH" "$scope" "$T/notes.txt" 80 3 41 1)
	logged '^highlight -O ansi --force .*/notes\.txt$'
	eq "cut to the height" "1
2
3" "$out"
}

# w3m gets the pane's width ($2); upstream passed $4, the x position.
t_fetch_scope_html_width() {
	export TERMINAL_BROWSER=w3m
	scope=$(scope_path)
	# scope hands HTML to html-to-text (see dependencies.sh), which feeds the
	# page to w3m on stdin: the preview width must reach the renderer.
	printf '#!/bin/sh\necho "w3m $* <$(cat)" >>"$VT_STATE/log"\n' >"$T/bin/w3m"
	printf '#!/bin/sh\necho text/html\n' >"$T/bin/file"
	chmod +x "$T/bin/w3m" "$T/bin/file"
	echo '<p>page</p>' >"$T/page.html"
	"$VT_SH" "$scope" "$T/page.html" 57 20 41 1 >"$T/out"
	logged '^w3m -config /dev/null -dump -T text/html -cols 57 -I UTF-8 -O UTF-8 .*<<p>page</p>$'
}

t_fetch_mpv_socket_directory_failures() {
	[ -n "$VT_REAL_NVIM" ] || skip 'no native nvim for Lua fixture'
	VTC_REPO="$REPO" "$VT_REAL_NVIM" --headless -n -i NONE -u NONE \
		-l "$REPO/.local/share/vertrice/tests/mpv-socket.lua" >"$T/socket-check" 2>&1 ||
		fail "socket setup checks failed: $(cat "$T/socket-check")"
}

# Archives list through bsdtar, by the names ext takes.
t_fetch_scope_archives() {
	printf '#!/bin/sh\necho "bsdtar $*" >>"$VT_STATE/log"\n' >"$T/bin/bsdtar"
	chmod +x "$T/bin/bsdtar"
	for f in a.tar.gz b.tgz c.tar d.zip e.tar.bz2 f.7z g.iso h.rar; do
		: >"$T/$f"
		"$VT_SH" "$REPO/.config/lf/scope" "$T/$f" 80 20 41 1 >/dev/null
		logged "^bsdtar -tf $T/$f\$"
	done
	notlogged 'atool'
}

# No image previewer installed: a message, not a blank pane.
# Stand-ins that fail take the place of whatever this host has installed.
t_fetch_scope_image_message() {
	printf '#!/bin/sh\necho "image/png"\n' >"$T/bin/file"
	printf '#!/bin/sh\nexit 1\n' >"$T/bin/mediainfo"
	printf '#!/bin/sh\nexit 1\n' >"$T/bin/chafa"
	chmod +x "$T/bin/file" "$T/bin/mediainfo" "$T/bin/chafa"
	: >"$T/pic.png"
	out=$("$VT_SH" "$REPO/.config/lf/scope" "$T/pic.png" 80 20 41 1)
	has "names the file" "pic.png" "$out"
	has "says why it is blank" "(no image preview installed)" "$out"
}
