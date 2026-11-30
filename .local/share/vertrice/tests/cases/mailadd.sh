# vertrice mail add and check: provider lookup, the one step, the clipboard,
# the sending-login check and the answers handed to vertrice-mail (the fork,
# tested in mutt-wizard*). Stand-ins for the fork, xclip, dig and curl; one
# real curl against a fake TLS SMTP server when curl and openssl exist.

t_mailadd() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/mail-add.py" "$REPO" "$VT_SH" >"$T/out" 2>&1 ||
		fail "$(tail -n 30 "$T/out")"
}
