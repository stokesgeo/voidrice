# OpenCode: setup (network and builds replaced), the launcher, the root helper
# that installs its Node, and the installed OpenCode against a loopback provider.

t_opencode_setup() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	PYTHONDONTWRITEBYTECODE=1 python3 "$REPO/.local/share/vertrice/tests/opencode-setup.py" 2>&1 ||
		fail 'vertrice-opencode-setup checks'
}

t_opencode_launch() {
	g=$HOME/.local/share/vertrice-opencode/generations/g
	mkdir -p "$g"
	ln -s generations/g "$HOME/.local/share/vertrice-opencode/current"
	echo bundle >"$g/opencode.mjs"
	printf '#!/bin/sh\necho "node $*" >>"$VT_STATE/log"\n' >"$g/node"
	chmod +x "$g/node"
	"$VT_SH" "$REPO/.local/bin/openbsd/opencode" run 'a b' || fail 'launch'
	logged "^node --experimental-ffi --disable-warning=ExperimentalWarning $g/opencode.mjs run a b\$"
	mkdir -p "$HOME/.local/bin/openbsd"
	printf '#!/bin/sh\necho setup >>"$VT_STATE/log"\n' >"$HOME/.local/bin/openbsd/vertrice-opencode-setup"
	chmod +x "$HOME/.local/bin/openbsd/vertrice-opencode-setup"
	for word in update upgrade; do
		: >"$VT_STATE/log"
		"$VT_SH" "$REPO/.local/bin/openbsd/opencode" $word || fail "$word"
		logged '^setup$'
		notlogged '^node'
	done
	rm "$HOME/.local/share/vertrice-opencode/current"
	"$VT_SH" "$REPO/.local/bin/openbsd/opencode" 2>"$T/err" && fail 'ran without an install'
	has 'says what to do' 'run vertrice opencode setup' "$(cat "$T/err")"
}

# vertrice-node-install runs as root with no password (doas.conf): it takes
# only a VERSION-HASH id, and refuses everything else before touching a file.
t_opencode_node_install_ids() {
	h=$REPO/.local/share/openbsd/node-install
	echo x >"$T/node"
	for id in 26.4.0 26.4.0-0123 26.4.0-0123456789ab/x ../26.4.0-0123456789ab 26.4.0-0123456789AB \
		.26.4.0-0123456789ab 26..4.0-0123456789ab 'x 26.4.0-0123456789ab' ''; do
		DOAS_USER=$(id -un) "$VT_SH" "$h" "$T/node" "$id" 2>"$T/err" && fail "installed as '$id'"
		has "install '$id' refused" 'bad id' "$(cat "$T/err")"
		DOAS_USER=$(id -un) "$VT_SH" "$h" -r "$id" 2>"$T/err" && fail "removed '$id'"
		has "remove '$id' refused" 'bad id' "$(cat "$T/err")"
	done
	DOAS_USER=$(id -un) "$VT_SH" "$h" "$T/node" 2>"$T/err" && fail 'ran with one argument'
	DOAS_USER=$(id -un) "$VT_SH" "$h" -r 26.4.0-0123456789ab extra 2>"$T/err" && fail 'ran with extra arguments'
	(unset DOAS_USER; "$VT_SH" "$h" -r 26.4.0-0123456789ab 2>"$T/err") && fail 'ran without doas'
	has 'needs doas' 'through doas' "$(cat "$T/err")"
}

t_opencode_real() {
	[ -n "$VT_REAL_OPENCODE" ] || skip 'no OpenCode built by vertrice-opencode-setup'
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/openbsd/opencode/check.py" "$VT_REAL_OPENCODE" ||
		fail 'OpenCode against a loopback provider'
}
