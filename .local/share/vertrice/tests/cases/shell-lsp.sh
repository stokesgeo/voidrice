# vertrice-lsp-setup with stub git and go: install, up to date, failed
# builds, the generations it keeps. Builds nothing real.
t_shell_lsp_setup() {
	command -v python3 >/dev/null 2>&1 || skip 'python3 required'
	python3 "$REPO/.local/share/vertrice/tests/shell-lsp-setup.py" 2>&1 || fail 'vertrice-lsp-setup checks'
}

# The shell linter vertrice-lsp-setup built: shell-check and the language
# server, on good, bad and OpenBSD-only ksh.
t_shell_lsp_real() {
	[ "$VT_HOST" = OpenBSD ] || skip 'OpenBSD ksh only'
	[ -n "${VT_REAL_SHELL_LSP:-}" ] || not_built shell-lsp 'no shell linter built by vertrice-lsp-setup'
	command -v python3 >/dev/null 2>&1 || skip 'python3 required'
	python3 "$REPO/.local/share/vertrice/tests/shell-lsp-native.py" "$VT_REAL_SHELL_LSP" >"$T/out" 2>&1 ||
		fail "$(cat "$T/out")"
}

t_shell_lsp_shell_check_wrapper() {
	bin=$HOME/.local/share/vertrice-shell-lsp/current/shell-lsp-oksh
	mkdir -p "${bin%/*}"
	cat >"$bin" <<'EOF'
#!/bin/sh
printf '%s\n' "$@" >"$VT_STATE/args"
exit 7
EOF
	chmod 755 "$bin"
	"$VT_SH" "$REPO/.local/bin/shell-check" "$T/file with spaces.ksh" >"$T/out" 2>&1
	eq 'checker exit status' 7 "$?"
	eq 'checker arguments' "$(printf 'check\n-f\ngcc\n%s' "$T/file with spaces.ksh")" "$(cat "$VT_STATE/args")"
	"$VT_SH" "$REPO/.local/bin/shell-check" >"$T/out" 2>&1
	eq 'missing arguments' 2 "$?"
	rm "$bin"
	"$VT_SH" "$REPO/.local/bin/shell-check" "$T/file.ksh" >"$T/out" 2>&1
	eq 'missing binary' 1 "$?"
	has 'setup advice' 'run vertrice lsp setup' "$(cat "$T/out")"
}

t_shell_lsp_packaging() {
	sel
	for p in .local/bin/openbsd/vertrice-lsp-setup .local/bin/shell-check \
	    .config/ksh/.shellcheckrc .config/shell/.shellcheckrc \
	    .local/share/vertrice/shell-lsp-oksh/README.md \
	    .local/share/vertrice/shell-lsp-oksh/shell-lsp-oksh.patch \
	    .local/share/vertrice/tests/cases/shell-lsp.sh \
	    .local/share/vertrice/tests/shell-lsp-setup.py \
	    .local/share/vertrice/tests/shell-lsp-native.py; do
		[ -f "$REPO/$p" ] || fail "missing $p"
		e=$(git hash-object -w --stdin </dev/null)
		printf '100644 %s\t%s\n' "$e" "$p" | git update-index --index-info || fail "index $p"
	done
	takes .local/share/openbsd/sparse-checkout >"$T/x220"
	takes .local/share/darwin/sparse-checkout >"$T/mac"
	takes .local/share/vertrice/repo-only >"$T/repo"
	takes_all 'OpenBSD shell tooling' "$T/x220" .local/bin/openbsd/vertrice-lsp-setup \
	    .local/bin/shell-check .config/ksh/.shellcheckrc .config/shell/.shellcheckrc \
	    .local/share/vertrice/shell-lsp-oksh/README.md \
	    .local/share/vertrice/shell-lsp-oksh/shell-lsp-oksh.patch
	takes_all 'shell tooling tests' "$T/repo" .local/share/vertrice/tests/cases/shell-lsp.sh \
	    .local/share/vertrice/tests/shell-lsp-setup.py .local/share/vertrice/tests/shell-lsp-native.py
	none 'Mac excludes OpenBSD shell tools' '^\.local/bin/(openbsd/vertrice-lsp-setup|shell-check)$|^\.local/share/vertrice/shell-lsp-oksh/' "$T/mac"
}
