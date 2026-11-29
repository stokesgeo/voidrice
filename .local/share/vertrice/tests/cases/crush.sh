t_crush_launcher() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	mkdir -p "$HOME/.local/bin" "$HOME/.local/share/vertrice"
	cp "$REPO/.local/bin/vertrice-crush" "$HOME/.local/bin/vertrice-crush" || fail 'copy launcher'
	cp -R "$REPO/.local/share/vertrice/crush" "$HOME/.local/share/vertrice/crush" || fail 'copy assets'
	"$VT_SH" -n "$REPO/.local/bin/vertrice-crush" || fail 'launcher sh syntax'
	"$VT_KSH" -n "$REPO/.local/bin/vertrice-crush" || fail 'launcher ksh syntax'
	"$VT_SH" "$REPO/.local/share/vertrice/crush/test-launcher.sh" "$T/evidence" || fail 'launcher checks'
}

t_crush_context_and_tools() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	[ -x /usr/local/bin/crush ] || skip 'no Crush at /usr/local/bin/crush'
	python3 "$REPO/.local/share/vertrice/crush/test-fixture.py" "$T/evidence" || fail 'Crush context and tool checks'
}

t_crush_permissions_normal() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	[ -x /usr/local/bin/crush ] || skip 'no Crush at /usr/local/bin/crush'
	python3 "$REPO/.local/share/vertrice/crush/test-permissions.py" "$T/evidence" normal || fail 'Crush normal permission checks'
}

t_crush_permissions_attended() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	[ -x /usr/local/bin/crush ] || skip 'no Crush at /usr/local/bin/crush'
	python3 "$REPO/.local/share/vertrice/crush/test-permissions.py" "$T/evidence" attended || fail 'Crush attended permission checks'
}

t_crush_worker_runtime() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/crush/test-worker-runtime.py" || fail 'Crush worker runtime checks'
}

t_crush_worker_lsp() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	[ -x /usr/local/bin/crush ] || skip 'no Crush at /usr/local/bin/crush'
	python3 "$REPO/.local/share/vertrice/crush/test-worker-lsp.py" "$T/evidence" || fail 'Crush worker LSP checks'
}

t_crush_guide_selection() {
	sel
	guide=.config/crush/CRUSH.md
	[ -f "$REPO/$guide" ] || fail 'missing Crush guide'
	empty=$(git hash-object -w --stdin </dev/null)
	printf '100644 %s\t%s\n' "$empty" "$guide" | git update-index --index-info || fail 'index Crush guide'
	takes .local/share/openbsd/sparse-checkout >"$T/x220"
	takes .local/share/darwin/sparse-checkout >"$T/mac"
	takes .local/share/vertrice/repo-only >"$T/repo"
	takes_all 'OpenBSD Crush runtime' "$T/x220" "$guide" \
		.local/bin/vertrice-crush .local/share/vertrice/crush/README.md \
		.local/share/vertrice/crush/attended.json \
		.local/share/vertrice/crush/unattended.json \
		.local/share/vertrice/crush/research.json \
		.local/share/vertrice/crush/worker-shell-check
	none 'OpenBSD excludes Crush tests' '^\.local/share/vertrice/crush/test-' "$T/x220"
	none 'Mac excludes OpenBSD worker assets' '^\.local/share/vertrice/crush/' "$T/mac"
	none 'Mac excludes OpenBSD worker launcher' '^\.local/bin/vertrice-crush$' "$T/mac"
	takes_all 'Crush source checks' "$T/repo" \
		.local/share/vertrice/crush/test-launcher.sh \
		.local/share/vertrice/crush/test-fixture.py \
		.local/share/vertrice/crush/test-cancellation.py \
		.local/share/vertrice/crush/test-permissions.py \
		.local/share/vertrice/crush/test-worker-lsp.py \
		.local/share/vertrice/crush/test-worker-runtime.py \
		.local/share/vertrice/crush/test-worker-shell.py
}
