# Rules from the owner's values that tools carry out (~/.agents/VALUES.md):
# baselines of old breaks that may only shrink, and retired names that must
# not come back. ratchets.py says what each checks.

ratchet() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	command -v git >/dev/null 2>&1 || skip 'no git'
	git -C "$REPO" rev-parse -q --verify HEAD >/dev/null 2>&1 || skip 'not in a clone'
	python3 "$REPO/.local/share/vertrice/tests/ratchets.py" "$REPO" "$1" 2>&1 || fail "$2"
}

t_ratchet_classes() { ratchet classes 'a class outside the baseline, or a baseline line to strike'; }
t_ratchet_javascript() { ratchet javascript 'JavaScript outside Pi, or a baseline line to strike'; }
t_ratchet_gone() { ratchet gone 'a retired path or name came back'; }
t_ratchet_migrations() { ratchet migrations 'a migration step over 90 days older than the HEAD commit: delete it and list its old path in retired'; }

# The push gate: pre-push refuses a commit the full suite has not passed;
# pass-from takes a pass only from a log whose total says nothing failed on
# OpenBSD.
t_ratchet_push_gate() {
	command -v git >/dev/null 2>&1 || skip 'no git'
	tests=$REPO/.local/share/vertrice/tests
	r=$T/r
	git init -q "$r" && cd "$r" || fail 'git init'
	echo a >a && git add a && git -c user.name=t -c user.email=t@t commit -qm a || fail 'commit'
	sha=$(git rev-parse HEAD)
	push() { printf 'refs/heads/master %s refs/heads/master %s\n' "$1" "$sha" | "$VT_SH" "$tests/pre-push"; }
	push "$sha" 2>"$T/err" && fail 'pushed with no pass recorded'
	has 'says why' 'has not passed' "$(cat "$T/err")"
	printf '== 3 cases: 2 passed, 1 failed, 0 expected failures, 0 unexpected passes, 0 skipped on OpenBSD\nsuite-pass %s\n' "$sha" >"$T/bad"
	"$VT_SH" "$tests/pass-from" "$T/bad" 2>/dev/null && fail 'took a pass from a failing log'
	printf '== 3 cases: 3 passed, 0 failed, 0 expected failures, 0 unexpected passes, 0 skipped on OpenBSD\n' >"$T/prefix"
	"$VT_SH" "$tests/pass-from" "$T/prefix" 2>/dev/null && fail 'took a pass from a log with no suite-pass line'
	printf '== 3 cases: 3 passed, 0 failed, 0 expected failures, 0 unexpected passes, 0 skipped on OpenBSD\nsuite-pass %s\n' \
		0123456789012345678901234567890123456789 >"$T/other"
	"$VT_SH" "$tests/pass-from" "$T/other" 2>/dev/null && fail 'took a pass for a commit not in the repository'
	printf '== 3 cases: 3 passed, 0 failed, 0 expected failures, 0 unexpected passes, 0 skipped on OpenBSD\nsuite-pass %s\n' "$sha" >"$T/good"
	sed 's/ on OpenBSD$/ on Linux/' "$T/good" >"$T/linux"
	"$VT_SH" "$tests/pass-from" "$T/linux" 2>/dev/null && fail 'took a pass from a run off OpenBSD'
	"$VT_SH" "$tests/pass-from" "$T/good" >/dev/null || fail 'refused a passing log'
	push "$sha" || fail 'refused the commit that passed'
	echo b >a && git -c user.name=t -c user.email=t@t commit -qam b || fail 'commit'
	push "$(git rev-parse HEAD)" 2>/dev/null && fail 'pushed a newer commit on an older pass'
	push 0000000000000000000000000000000000000000 || fail 'refused a delete'
}

# The runner loads every case file into one shell, so a helper defined in two
# files silently replaces the other. Each helper name must be defined once.
t_ratchet_case_helpers() {
	dup=$(grep -h -o '^[A-Za-z_][A-Za-z0-9_]*() {' "$REPO"/.local/share/vertrice/tests/cases/*.sh | sort | uniq -d)
	[ -z "$dup" ] || fail "helpers defined in more than one case file: $dup"
}
