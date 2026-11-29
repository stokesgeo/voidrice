shell_builder_test() {
	command -v python3 >/dev/null 2>&1 || skip 'python3 required'
	python3 "$REPO/.local/share/vertrice/tests/shell-lsp-builder.py" "$@" || fail 'builder preservation checks'
}

t_shell_lsp_builder_success() {
	shell_builder_test Builder.test_success Builder.test_competing_builders
}

t_shell_lsp_builder_refusal() {
	shell_builder_test Builder.test_refuse_existing Builder.test_arguments_and_missing_patch
}

t_shell_lsp_builder_source() {
	shell_builder_test Builder.test_refuse_dirty_and_wrong_pin
}

t_shell_lsp_builder_failure() {
	shell_builder_test Builder.test_failures
}

t_shell_lsp_builder_go_failure() {
	shell_builder_test Builder.test_go_failures Builder.test_interruption
}

t_shell_lsp_builder_publication() {
	shell_builder_test Builder.test_publication_failure Builder.test_interrupt_after_publication
}

t_shell_lsp_shell_check_wrapper() {
	mkdir -p "$HOME/.local/bin"
	cat >"$HOME/.local/bin/shell-lsp-oksh" <<'EOF'
#!/bin/sh
printf '%s\n' "$@" >"$VT_STATE/args"
exit 7
EOF
	chmod 755 "$HOME/.local/bin/shell-lsp-oksh"
	"$VT_SH" "$REPO/.local/bin/shell-check" "$T/file with spaces.ksh" >"$T/out" 2>&1
	eq 'checker exit status' 7 "$?"
	eq 'checker arguments' "$(printf 'check\n-f\ngcc\n%s' "$T/file with spaces.ksh")" "$(cat "$VT_STATE/args")"
	"$VT_SH" "$REPO/.local/bin/shell-check" >"$T/out" 2>&1
	eq 'missing arguments' 2 "$?"
	rm "$HOME/.local/bin/shell-lsp-oksh"
	"$VT_SH" "$REPO/.local/bin/shell-check" "$T/file.ksh" >"$T/out" 2>&1
	eq 'missing binary' 1 "$?"
	has 'explicit installation advice' 'before explicit installation' "$(cat "$T/out")"
}

t_shell_lsp_packaging() {
	sel
	for p in .local/bin/vertrice-shell-lsp-oksh .local/bin/shell-check \
	    .config/ksh/.shellcheckrc .config/shell/.shellcheckrc \
	    .local/share/vertrice/shell-lsp-oksh/README.md \
	    .local/share/vertrice/shell-lsp-oksh/shell-lsp-oksh.patch \
	    .local/share/vertrice/tests/cases/shell-lsp.sh \
	    .local/share/vertrice/tests/shell-lsp-builder.py \
	    .local/share/vertrice/tests/shell-lsp-native.py; do
		[ -f "$REPO/$p" ] || fail "missing $p"
		e=$(git hash-object -w --stdin </dev/null)
		printf '100644 %s\t%s\n' "$e" "$p" | git update-index --index-info || fail "index $p"
	done
	takes .local/share/openbsd/sparse-checkout >"$T/x220"
	takes .local/share/darwin/sparse-checkout >"$T/mac"
	takes .local/share/vertrice/repo-only >"$T/repo"
	takes_all 'OpenBSD shell tooling' "$T/x220" .local/bin/vertrice-shell-lsp-oksh \
	    .local/bin/shell-check .config/ksh/.shellcheckrc .config/shell/.shellcheckrc \
	    .local/share/vertrice/shell-lsp-oksh/README.md \
	    .local/share/vertrice/shell-lsp-oksh/shell-lsp-oksh.patch
	takes_all 'shell tooling tests' "$T/repo" .local/share/vertrice/tests/cases/shell-lsp.sh \
	    .local/share/vertrice/tests/shell-lsp-builder.py .local/share/vertrice/tests/shell-lsp-native.py
	none 'Mac excludes OpenBSD shell tools' '^\.local/bin/(vertrice-shell-lsp-oksh|shell-check)$|^\.local/share/vertrice/shell-lsp-oksh/' "$T/mac"
}
