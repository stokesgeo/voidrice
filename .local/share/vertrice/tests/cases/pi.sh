# Pi: the launcher, setup (stub npm), the theme, the shell tools, and the
# installed stock Pi with ~/.config/pi's extensions.

pi_app() {
	app=$HOME/.local/share/vertrice-pi
	mkdir -p "$app/generations/g/node_modules/.bin"
	ln -s generations/g "$app/current"
	printf '#!/bin/sh\necho "pi $* $PI_SKIP_VERSION_CHECK $PI_TELEMETRY ${PI_SELF_UPDATE_COMMAND##*/}" >>"$VT_STATE/log"\n' \
		>"$app/generations/g/node_modules/.bin/pi"
	chmod +x "$app/generations/g/node_modules/.bin/pi"
}

t_pi_launch() {
	pi_app
	"$VT_SH" "$REPO/.local/bin/openbsd/pi" --continue </dev/null >/dev/null 2>&1 || fail 'launch'
	logged '^pi --continue 1 0 vertrice-pi-setup$'
}

t_pi_launch_missing() {
	"$VT_SH" "$REPO/.local/bin/openbsd/pi" >"$T/out" 2>&1 && fail 'ran without an install'
	has 'says what to do' 'run vertrice-pi-setup' "$(cat "$T/out")"
}

t_pi_setup() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/pi-setup.py" 2>&1 || fail 'vertrice-pi-setup checks'
}

# The installed stock Pi answers a loopback provider with this tree's
# ~/.config/pi (extensions, settings) and ~/.agents/skills in place.
t_pi_real() {
	[ -n "$VT_REAL_PI" ] || skip 'no Pi installed by vertrice-pi-setup'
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
