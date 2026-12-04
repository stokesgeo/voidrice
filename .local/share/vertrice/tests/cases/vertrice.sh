# vertrice: the one door to Vertrice's commands, and the status an agent
# reads first.

# The router, with the repository's commands on PATH after the case's own
# stand-ins and the mocks, before any installed ones.
vertrice() {
	PATH=$T/bin:$VT_MOCKS:$REPO/.local/bin/openbsd:$REPO/.local/bin:$PATH \
	    "$VT_SH" "$REPO/.local/bin/vertrice" "$@"
}

# vertrice_stub NAME [HEADER...]: a command in $T/bin that logs its arguments,
# with these vertrice: header lines.
vertrice_stub() {
	mkdir -p "$T/bin"
	n=$1; shift
	{ echo '#!/bin/sh'; for h; do echo "# vertrice:$h"; done
	  echo "echo \"$n \$*\" >>\"\$VT_STATE/log\""; } >"$T/bin/$n"
	chmod +x "$T/bin/$n"
}

# A home repository like the installed one: a bare repo at
# ~/.local/share/vertrice.git with HOME as its work tree.
vertrice_home_repo() {
	command -v git >/dev/null 2>&1 || skip 'no git'
	mkdir -p "$HOME/.config/demo"
	git init -q --bare "$HOME/.local/share/vertrice.git" || fail 'git init'
	hg() { git --git-dir="$HOME/.local/share/vertrice.git" --work-tree="$HOME" "$@"; }
	echo shipped >"$HOME/.config/demo/conf"
	hg add .config/demo/conf && hg -c user.name=t -c user.email=t@t commit -qm ship || fail 'commit'
}

# Every command describes itself; help is made from that.
t_vertrice_headers() {
	missing=
	for f in "$REPO"/.local/bin/vertrice-* "$REPO"/.local/bin/*/vertrice-*; do
		[ -f "$f" ] || continue
		sed -n '2,9p' "$f" | grep -q '^# vertrice:summary=.' || missing="$missing ${f#"$REPO"/}"
	done
	eq 'every vertrice-* has a vertrice:summary header' '' "$missing"
	out=$(vertrice help) || fail 'help failed'
	has 'help gives a summary' 'vertrice mail add ADDRESS' "$out"
	has 'help gives the summary text' 'Set up mail for an address' "$out"
	has 'help marks a root command' 'as root' "$out"
	hasnt 'help leaves out hidden commands' 'openfile' "$out"
	eq 'vertrice alone is help' "$out" "$(vertrice)"
}

t_vertrice_routes() {
	vertrice_stub vertrice-demo 'summary=Demo'
	vertrice_stub vertrice-demo-go 'summary=Demo go'
	vertrice_stub vertrice-mail-add 'summary=Stand-in'
	vertrice_stub vertrice-update 'summary=Stand-in'
	vertrice mail add x@y.z || fail 'mail add failed'
	logged '^vertrice-mail-add x@y.z$'
	vertrice demo go a b || fail 'demo go failed'
	logged '^vertrice-demo-go a b$'
	vertrice demo stop now || fail 'demo failed'
	logged '^vertrice-demo stop now$'
	err=$(vertrice nonsense 2>&1); eq 'an unknown command is a usage error' 2 "$?"
	has 'an unknown command shows help' 'Demo go' "$err"
	vertrice update --user || fail 'update failed'
	logged '^vertrice-update --user$'
	vertrice_stub vertrice-update-system 'summary=Stand-in'
	vertrice update system --check || fail 'update system failed'
	logged '^vertrice-update-system --check$'
	if [ "$(id -u)" -ne 0 ]; then
		vertrice_stub vertrice-demo-root 'summary=As root' 'requires-doas=true'
		vertrice demo root y
		logged '^doas .*/vertrice-demo-root y$'
	fi
	err=$(vertrice restart cwm 2>&1) && fail 'restarted with no X session'
	has 'restart says it needs X' 'no DISPLAY' "$err"
	vertrice_stub cwm
	mkdir -p "$HOME/.config/cwm" && : >"$HOME/.config/cwm/cwmrc"
	DISPLAY=:0 vertrice restart cwm >/dev/null 2>&1
	logged '^cwm -n -c .*/cwm/cwmrc$'
	logged '^pkill -HUP -x cwm$'
	DISPLAY=:0 vertrice restart nothing >/dev/null 2>&1 && fail 'restarted an unknown component'
	return 0
}

# The updater keeps its installed name, which root's cron runs; vertrice
# lists it as update system, not as upgrade.
t_vertrice_update_system() {
	f=$REPO/.local/bin/openbsd/vertrice-update-system
	eq 'update system runs as root' true "$(sed -n 's/^# vertrice:requires-doas=//p' "$f")"
	grep -qx 'exec /usr/local/sbin/vertrice-upgrade "$@"' "$f" || fail 'update system does not run the installed updater'
	eq 'the updater is not listed' true "$(sed -n '2,9s/^# vertrice:hidden=//p' "$REPO/.local/share/openbsd/upgrade.sh")"
	has 'help lists update system' 'vertrice update system [--check | --boot]' "$(vertrice help)"
}

t_vertrice_refresh() {
	vertrice_home_repo
	echo mine >"$HOME/.config/demo/conf"
	out=$(vertrice refresh "$HOME/.config/demo/conf" </dev/null) || fail "refresh failed: $out"
	eq 'the file is Vertrice'\''s again' shipped "$(cat "$HOME/.config/demo/conf")"
	backup=$(find "$XDG_STATE_HOME" "$HOME/.local/state" -path '*/vertrice/refresh/*/.config/demo/conf' 2>/dev/null | head -n 1)
	[ -n "$backup" ] || fail 'no backup of the owner'\''s version'
	eq 'the backup holds the owner'\''s version' mine "$(cat "$backup")"
	has 'says where the backup is' "$backup" "$out"
	has 'an unchanged file is left alone' 'already' "$(vertrice refresh "$HOME/.config/demo/conf" </dev/null)"
	echo x >"$HOME/.config/demo/other"
	err=$(vertrice refresh "$HOME/.config/demo/other" 2>&1 </dev/null) && fail 'refreshed a file Vertrice does not ship'
	has 'says it is not Vertrice'\''s' 'not one of Vertrice' "$err"
}

t_vertrice_status() {
	vertrice_home_repo
	echo changed >"$HOME/.config/demo/conf"
	setsysctl kern.version 'OpenBSD 8.0-current (GENERIC.MP) #167: Fri Nov 27 2026'
	gen=$HOME/.local/share/vertrice-pi/generations/1.6.0-x
	mkdir -p "$gen" && ln -s generations/1.6.0-x "$HOME/.local/share/vertrice-pi/current"
	printf '{"package": "@earendil-works/pi-coding-agent", "version": "1.6.0"}\n' >"$gen/installation.json"
	gen=$HOME/.local/share/vertrice-crush/generations/v0.102.0-x
	mkdir -p "$gen" && ln -s generations/v0.102.0-x "$HOME/.local/share/vertrice-crush/current"
	printf '{\n  "tag": "v0.102.0",\n  "upstream": "u"\n}\n' >"$gen/installation.json"
	mkdir -p "$HOME/.local/state/vertrice/notices"
	echo 'hermes v0.24.0: fails its check (staying on v0.23.3)' >"$HOME/.local/state/vertrice/notices/hermes"
	mkdir -p "$HOME/.local/share/openbsd/migrations" "$HOME/.local/state/vertrice"
	: >"$HOME/.local/share/openbsd/migrations/2026-11-28-ran"
	: >"$HOME/.local/share/openbsd/migrations/2026-11-29-waits"
	echo 2026-11-28-ran >"$HOME/.local/state/vertrice/migrations"
	echo 2026-11-27T03:52:10+0000 >"$HOME/.local/state/vertrice/updated"
	touch -m -t 202611270352 "$HOME/.local/state/vertrice/updated"
	out=$(vertrice status </dev/null) || fail 'status failed'
	has 'when your files updated, flagged' 'your files updated: 2026-11-27T03:52:10+0000 (over 2 days ago' "$out"
	has 'the system' 'OpenBSD 8.0-current' "$out"
	has 'the home commit and changes' '1 changed file' "$out"
	has 'Pi version' 'pi=1.6.0' "$out"
	has 'Crush tag' 'crush=v0.102.0' "$out"
	has 'a notice' 'hermes: hermes v0.24.0: fails its check' "$out"
	has 'the waiting migration' 'migrations waiting: 2026-11-29-waits' "$out"
	hasnt 'not the one that ran' '2026-11-28-ran' "$out"
	notlogged '^doas'
	if command -v python3 >/dev/null 2>&1; then
		vertrice status --json | python3 -c '
import json, sys
d = json.load(sys.stdin)
assert d["tools"] == {"crush": "v0.102.0", "pi": "1.6.0"}, d["tools"]
assert d["home"]["changed"] == 1 and d["pending_migrations"] == ["2026-11-29-waits"], d
assert d["notices"][0].startswith("hermes: "), d["notices"]
assert d["updated"]["user"] == "2026-11-27T03:52:10+0000" and d["updated"]["user_stale"] is True, d["updated"]' || fail 'status --json is wrong'
	fi
}
