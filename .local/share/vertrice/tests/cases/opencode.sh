# OpenCode: setup (network and builds replaced), the launcher, the root helper
# that installs its Node, and the installed OpenCode against a loopback provider.

t_opencode_setup() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	PYTHONDONTWRITEBYTECODE=1 python3 "$REPO/.local/share/vertrice/tests/opencode-setup.py" 2>&1 ||
		fail 'vertrice-opencode-setup checks'
}

t_opencode_launch() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3 for the agent guard'
	export PYTHONDONTWRITEBYTECODE=1
	g=$HOME/.local/share/vertrice-opencode/generations/g
	mkdir -p "$g" "$HOME/.local/share/openbsd"
	ln -s "$REPO/.local/share/openbsd/guard" "$HOME/.local/share/openbsd/guard"
	ln -s generations/g "$HOME/.local/share/vertrice-opencode/current"
	echo bundle >"$g/opencode.mjs"
	printf '#!/bin/sh\necho "node $*" >>"$VT_STATE/log"\necho "$OPENCODE_CONFIG_CONTENT" >"$VT_STATE/config"\n' \
		>"$g/node"
	chmod +x "$g/node"
	"$VT_SH" "$REPO/.local/bin/openbsd/opencode" run 'a b' || fail 'launch'
	logged "^node --experimental-ffi --disable-warning=ExperimentalWarning $g/opencode.mjs run a b\$"
	has 'the guard as permissions' '"action": "shell", "resource": "npm install *", "effect": "ask"' \
		"$(cat "$VT_STATE/config")"
	OPENCODE_CONFIG_CONTENT='{"model": "m"}' "$VT_SH" "$REPO/.local/bin/openbsd/opencode" ||
		fail 'launch with a configuration'
	has 'keeps the configuration' '"model": "m"' "$(cat "$VT_STATE/config")"
	rm "$HOME/.local/share/openbsd/guard"
	: >"$VT_STATE/log"
	"$VT_SH" "$REPO/.local/bin/openbsd/opencode" 2>"$T/err" && fail 'ran without the guard'
	notlogged '^node'
	has 'says why' 'agent guard could not run' "$(cat "$T/err")"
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

# The agent guard's rules as OpenCode permissions, judged the way the OpenCode
# release the test models judges them: a private key refused, npm asked
# about, the rest as before. With an OpenCode built, it must be that release.
t_opencode_guard() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/opencode-guard.py" "$REPO" ${VT_REAL_OPENCODE:+"$VT_REAL_OPENCODE"} >"$T/out" 2>&1 ||
		fail "$(cat "$T/out")"
}

# After `vertrice rollback opencode` from the release the model is of, the
# release before it is installed on purpose and the guard case still passes.
# Any other release fails, as before.
t_opencode_guard_after_rollback() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	export PYTHONDONTWRITEBYTECODE=1
	guard=$REPO/.local/share/vertrice/tests/opencode-guard.py
	model=$(sed -n "s/^MODEL = '\([^']*\)'.*/\1/p" "$guard")
	app=$T/vertrice-opencode
	mkdir -p "$app/generations/g"
	echo '{"tag": "v0.0.1"}' >"$app/generations/g/installation.json"
	python3 "$guard" "$REPO" "$app/generations/g" >"$T/out" 2>&1 && fail 'another release passed'
	has 'asks for the model to follow' "permissions is $model's" "$(cat "$T/out")"
	echo "$model" >"$app/skip"
	python3 "$guard" "$REPO" "$app/generations/g" >"$T/out" 2>&1 || fail "$(cat "$T/out")"
	echo v0.0.2 >"$app/skip"
	python3 "$guard" "$REPO" "$app/generations/g" >"$T/out" 2>&1 && fail 'a skip of another release passed'
	:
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
	[ -n "$VT_REAL_OPENCODE" ] || not_built opencode 'no OpenCode built by vertrice-opencode-setup'
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/openbsd/opencode/check.py" "$VT_REAL_OPENCODE" ||
		fail 'OpenCode against a loopback provider'
}
