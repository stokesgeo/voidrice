# vertrice mail add and check: provider lookup, the one step, the clipboard,
# and the secret handed to vertrice-mail (mutt-wizard,
# tested in mutt-wizard.sh). Stand-ins for it, xclip, dig and curl.

t_mailadd() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/mail-add.py" "$REPO" "$VT_SH" >"$T/out" 2>&1 ||
		fail "$(tail -n 30 "$T/out")"
}
