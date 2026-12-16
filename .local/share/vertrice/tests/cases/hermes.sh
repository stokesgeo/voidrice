# Hermes: setup (stub git, uv, pkg_info), the launcher, and the installed
# Hermes against a loopback provider.

t_hermes_setup() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/hermes-setup.py" 2>&1 || fail 'vertrice-hermes-setup checks'
}

t_hermes_launch() {
	h=$HOME/.local/share/vertrice-hermes/generations/g/venv/bin
	mkdir -p "$h" "${XDG_CACHE_HOME:-$HOME/.cache}"
	ln -s generations/g "$HOME/.local/share/vertrice-hermes/current"
	printf '#!/bin/sh\necho "hermes $* ${HERMES_LIGHT-unset}" >>"$VT_STATE/log"\n' >"$h/hermes"
	chmod +x "$h/hermes"
	echo day >"${XDG_CACHE_HOME:-$HOME/.cache}/theme"
	"$VT_SH" "$REPO/.local/bin/openbsd/hermes" chat || fail 'launch'
	logged '^hermes chat 1$'
	HERMES_LIGHT=0 "$VT_SH" "$REPO/.local/bin/openbsd/hermes" chat || fail 'launch'
	logged '^hermes chat 0$'
	mkdir -p "$HOME/.local/bin/openbsd"
	printf '#!/bin/sh\necho setup >>"$VT_STATE/log"\n' >"$HOME/.local/bin/openbsd/vertrice-hermes-setup"
	chmod +x "$HOME/.local/bin/openbsd/vertrice-hermes-setup"
	"$VT_SH" "$REPO/.local/bin/openbsd/hermes" update || fail 'update'
	logged '^setup$'
	rm "$HOME/.local/share/vertrice-hermes/current"
	"$VT_SH" "$REPO/.local/bin/openbsd/hermes" 2>"$T/err" && fail 'ran without an install'
	has 'says what to do' 'run vertrice hermes setup' "$(cat "$T/err")"
}

t_hermes_real() {
	[ -n "$VT_REAL_HERMES" ] || not_built hermes 'no Hermes built by vertrice-hermes-setup'
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/openbsd/hermes/check.py" "$VT_REAL_HERMES" || fail 'Hermes against a loopback provider'
}

# The vertrice-guard plugin: what Hermes's prompt is asked about, what is
# refused when no one can answer, and what runs.
t_hermes_guard() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/hermes-guard.py" "$REPO" >"$T/out" 2>&1 || fail "$(cat "$T/out")"
}
