# vertrice: the one door to Vertrice's commands, and the status an agent
# reads first.

vertrice() { "$VT_SH" "$REPO/.local/bin/openbsd/vertrice" "$@"; }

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

t_vertrice_commands() {
	mkdir -p "$HOME/.local" && cp -R "$REPO/.local/bin" "$HOME/.local/" || fail 'copy commands'
	out=$(vertrice commands) || fail 'commands failed'
	has 'lists vertrice-update' 'vertrice-update' "$out"
	has 'lists a status block' 'sb-clock' "$out"
	has 'lists itself' 'vertrice ' "$out"
	has 'takes a Python docstring' 'vertrice-pi-setup' "$out"
	missing=$(printf '%s\n' "$out" | awk 'NF < 2 { print $1 }')
	eq 'every command has a summary line (its first comment)' '' "$missing"
	hasnt 'leaves out the Mac commands' 'darwin' "$(vertrice commands --json)"
	n=$(find "$HOME/.local/bin" -name darwin -prune -o -type f -perm -u+x -print | wc -l | tr -d ' ')
	eq 'lists every OpenBSD command' "$n" "$(printf '%s\n' "$out" | wc -l | tr -d ' ')"
	if command -v python3 >/dev/null 2>&1; then
		vertrice commands --json | python3 -c 'import json, sys; d = json.load(sys.stdin); assert all(c["summary"] for c in d)' ||
			fail '--json is not valid JSON with a summary for each'
	fi
}

t_vertrice_dispatch() {
	has 'help names the groups' 'vertrice restart' "$(vertrice help)"
	vertrice nonsense >/dev/null 2>&1; eq 'an unknown group is a usage error' 2 "$?"
	mkdir -p "$T/bin"
	printf '#!/bin/sh\necho "vertrice-update $*" >>"%s/log"\n' "$VT_STATE" >"$T/bin/vertrice-update"
	chmod +x "$T/bin/vertrice-update"
	vertrice update --user || fail 'update failed'
	logged '^vertrice-update --user$'
	err=$(vertrice restart cwm 2>&1) && fail 'restarted with no X session'
	has 'restart says it needs X' 'no DISPLAY' "$err"
	printf '#!/bin/sh\necho "cwm $*" >>"%s/log"\n' "$VT_STATE" >"$T/bin/cwm"
	chmod +x "$T/bin/cwm"
	mkdir -p "$HOME/.config/cwm" && : >"$HOME/.config/cwm/cwmrc"
	DISPLAY=:0 vertrice restart cwm >/dev/null 2>&1
	logged '^cwm -n -c .*/cwm/cwmrc$'
	logged '^pkill -HUP -x cwm$'
	DISPLAY=:0 vertrice restart nothing >/dev/null 2>&1 && fail 'restarted an unknown component'
	return 0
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
	out=$(vertrice status </dev/null) || fail 'status failed'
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
assert d["notices"][0].startswith("hermes: "), d["notices"]' || fail 'status --json is wrong'
	fi
}
