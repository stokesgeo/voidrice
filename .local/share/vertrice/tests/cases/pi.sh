# Pi: the launcher, setup (stub npm), the theme, the shell tools, and the
# installed stock Pi with ~/.config/pi's extensions.

pi_app() {
	app=$HOME/.local/share/vertrice-pi
	mkdir -p "$app/generations/g/node_modules/.bin"
	ln -s generations/g "$app/current"
	printf '#!/bin/sh\necho "pi $* $PI_SKIP_VERSION_CHECK $PI_TELEMETRY ${PI_SELF_UPDATE_COMMAND##*/}" >>"$VT_STATE/log"\necho "$PI_CODING_AGENT_DIR $PI_CODING_AGENT_SESSION_DIR" >"$VT_STATE/pi-dirs"\n' \
		>"$app/generations/g/node_modules/.bin/pi"
	chmod +x "$app/generations/g/node_modules/.bin/pi"
}

t_pi_launch() {
	pi_app
	"$VT_SH" "$REPO/.local/bin/openbsd/pi" --continue </dev/null >/dev/null 2>&1 || fail 'launch'
	logged '^pi --continue 1 0 vertrice-pi-setup$'
	# Pi's extensions (the guard among them) and sign-in are where the
	# launcher points it, not in ~/.pi.
	eq 'agent and session directories' "$XDG_CONFIG_HOME/pi $XDG_DATA_HOME/pi/sessions" "$(cat "$VT_STATE/pi-dirs")"
	(unset XDG_CONFIG_HOME XDG_DATA_HOME; "$VT_SH" "$REPO/.local/bin/openbsd/pi" </dev/null >/dev/null 2>&1) || fail 'launch'
	eq 'agent and session directories without XDG' "$HOME/.config/pi $HOME/.local/share/pi/sessions" "$(cat "$VT_STATE/pi-dirs")"
}

t_pi_launch_missing() {
	"$VT_SH" "$REPO/.local/bin/openbsd/pi" >"$T/out" 2>&1 && fail 'ran without an install'
	has 'says what to do' 'run vertrice pi setup' "$(cat "$T/out")"
}

t_pi_setup() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/pi-setup.py" 2>&1 || fail 'vertrice-pi-setup checks'
}

# The installed stock Pi answers a loopback provider with this tree's
# ~/.config/pi (extensions, settings) and ~/.agents/skills in place.
t_pi_real() {
	[ -n "$VT_REAL_PI" ] || not_built pi 'no Pi installed by vertrice-pi-setup'
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	mkdir -p "$HOME/.config" "$HOME/.agents"
	cp -R "$REPO/.config/pi" "$HOME/.config/pi"
	cp -R "$REPO/.agents/skills" "$HOME/.agents/skills"
	cp "$REPO/.local/share/openbsd/pi/settings.json" "$HOME/.config/pi/settings.json"
	python3 "$REPO/.local/share/openbsd/pi/check.py" "$VT_REAL_PI" || fail 'Pi with the extensions'
}

t_pi_terminal_theme_uses_live_palette() {
	command -v node >/dev/null 2>&1 || skip 'Node unavailable for theme check'
	node - "$REPO/.config/pi/themes/vertrice.json" <<'JS'
const assert = require('node:assert/strict');
const fs = require('node:fs');
const theme = JSON.parse(fs.readFileSync(process.argv[2]));
assert.equal(theme.name, 'vertrice');
assert.equal(theme.colors.toolSuccessBg, '');
assert.equal(theme.colors.userMessageBg, 7);
assert.equal(theme.colors.userMessageText, 0);
for (const role of ['muted', 'dim', 'thinkingText', 'toolOutput', 'borderMuted']) assert.equal(theme.colors[role], 8);
assert(Object.values(theme.colors).every(c => c === '' || (Number.isInteger(c) && c >= 0 && c < 16)));
JS
	[ $? -eq 0 ] || fail 'theme caches RGB instead of live terminal colors'
}

t_pi_shell_tools_registered_extension() {
	[ -n "${VT_REAL_NODE:-}" ] || skip 'Node unavailable for shell extension checks'
	"$VT_REAL_NODE" "$REPO/.local/share/vertrice/tests/pi-shell-tools.mjs" "$REPO" || fail 'registered shell extension and admission'
}

# Vertrice's Pi extensions, each loaded from source with stand-ins for Pi.
t_pi_child_policy() {
	command -v node >/dev/null 2>&1 || skip 'Node unavailable for the subagent child policy'
	node "$REPO/.local/share/vertrice/tests/pi-child-policy.mjs" "$REPO" >"$T/out" 2>&1 || fail "$(cat "$T/out")"
}

t_pi_child_cancel() {
	command -v node >/dev/null 2>&1 || skip 'Node unavailable for subagent cancellation'
	node "$REPO/.local/share/vertrice/tests/pi-child-cancel.mjs" "$REPO" >"$T/out" 2>&1 || fail "$(cat "$T/out")"
}

t_pi_conversation_labels() {
	command -v node >/dev/null 2>&1 || skip 'Node unavailable for conversation checks'
	node "$REPO/.local/share/vertrice/tests/pi-action-summary.mjs" >"$T/out" 2>&1 || fail "$(cat "$T/out")"
	node "$REPO/.local/share/vertrice/tests/pi-conversation.mjs" "$REPO" >"$T/out" 2>&1 || fail "$(cat "$T/out")"
}

t_pi_subagent_renderer() {
	command -v node >/dev/null 2>&1 || skip 'Node unavailable for renderer checks'
	node "$REPO/.local/share/vertrice/tests/pi-render.mjs" "$REPO" >"$T/out" 2>&1 || fail "$(cat "$T/out")"
}

t_pi_footer() {
	command -v node >/dev/null 2>&1 || skip 'Node unavailable for the footer'
	node "$REPO/.local/share/vertrice/tests/pi-footer.mjs" "$REPO" >"$T/out" 2>&1 || fail "$(cat "$T/out")"
}

t_pi_guards() {
	command -v node >/dev/null 2>&1 || skip 'Node unavailable for the guard checks'
	command -v python3 >/dev/null 2>&1 || skip 'no python3 for the agent guard'
	node "$REPO/.local/share/vertrice/tests/pi-guards.mjs" "$REPO" >"$T/out" 2>&1 || fail "$(cat "$T/out")"
}

t_pi_changes() {
	command -v node >/dev/null 2>&1 || skip 'Node unavailable for the changes checks'
	node "$REPO/.local/share/vertrice/tests/pi-changes.mjs" "$REPO" >"$T/out" 2>&1 || fail "$(cat "$T/out")"
}
