# The mail launchers and the test wiring. mutt-wizard itself: mutt-wizard.sh.

t_mail_runtime_launchers() {
	# The launchers run the runtime beside them in the checkout, not one
	# under XDG_DATA_HOME (here the case's empty home).
	cat >"$T/bin/mbsync" <<'EOF'
#!/bin/sh
printf '%s\n' "$@" >"$VT_STATE/sync-args"
EOF
	cat >"$T/bin/xdg-open" <<'EOF'
#!/bin/sh
printf '%s\n' "$1" >"$VT_STATE/opened"
EOF
	printf '#!/bin/sh\nexit 1\n' >"$T/bin/pgrep"
	chmod +x "$T/bin/mbsync" "$T/bin/xdg-open" "$T/bin/pgrep"
	mkdir -p "$HOME/.config/mutt"
	printf 'Channel fixture\n' >"$HOME/.mbsyncrc"
	MBSYNCRC="$HOME/.mbsyncrc" "$REPO/.local/bin/openbsd/vertrice-mail-sync" fixture </dev/null || fail 'sync launcher'
	eq 'sync argv' "-c
$HOME/.mbsyncrc
-q
fixture" "$(cat "$VT_STATE/sync-args")"
	printf 'local attachment\n' >"$T/a file.pdf"
	"$REPO/.local/bin/openbsd/vertrice-mail-openfile" "$T/a file.pdf" || fail 'attachment launcher'
	n=0
	until [ -s "$VT_STATE/opened" ] || [ $n -ge 50 ]; do sleep 0.1; n=$((n + 1)); done
	cmp "$T/a file.pdf" "$(cat "$VT_STATE/opened")" || fail 'opened copy differs'
	grep -Fq 'text/html; vertrice-mail-openfile %s' "$REPO/.config/mutt/mailcap" || fail 'mailcap launcher mismatch'
}

# Every mail test method is a case (mail-wiring.py).
t_mail_wiring() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	PYTHONDONTWRITEBYTECODE=1 python3 "$REPO/.local/share/vertrice/tests/mail-wiring.py" >"$T/out" 2>&1 ||
		fail "$(tail -n 30 "$T/out")"
}
