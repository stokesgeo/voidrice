# calendar(1) reminders: the starter file and the shared agent instructions.
# The nightly daily(8) run mails the reminders; vertrice installs nothing for it.

t_calendar_starter() {
	# calendar runs cpp on the file first (usr.bin/calendar/io.c: cpp
	# -traditional -undef -U__GNUC__ -P -I. -w). What is left must be
	# reminders only: a date, a tab, the text.
	command -v cpp >/dev/null 2>&1 || skip "no cpp on this host"
	f=$REPO/.calendar/calendar
	out=$(cpp -traditional -undef -U__GNUC__ -P -I. -w <"$f" | grep .)
	[ -n "$out" ] || fail "no reminder lines"
	hasnt "the comment is gone" "/*" "$out"
	eq "every line: a date, a tab, the text" "" \
		"$(printf '%s\n' "$out" | grep -v '^[^	]*[0-9A-Za-z*][^	]*	[^	]')"
	# daily(8) mails through calendar -a: a nomail file would stop it.
	[ ! -e "$REPO/.calendar/nomail" ] || fail "~/.calendar/nomail stops the mail"
}

t_calendar_agents_md() {
	# The shared agent instructions say where the reminders are and how to add one.
	f=$REPO/.local/share/vertrice-agents/templates/AGENTS.md
	grep -q '~/.calendar/calendar' "$f" || fail "AGENTS.md: no calendar path"
	grep -q 'calendar(1)' "$f" || fail "AGENTS.md: no format"
}
