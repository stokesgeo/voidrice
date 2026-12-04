# The owner's ~/.agents/AGENTS.md, as Pi loads it; no live personal home,
# network or credential access. Crush's side is crush_agents (crush.sh).
t_agents_pi_instructions() {
	command -v node >/dev/null 2>&1 || skip 'Node unavailable'
	node "$REPO/.local/share/vertrice/tests/pi-shared-instructions.mjs" "$REPO"
}

# The agent guard all four assistants check: private paths, the project's
# edge, dependency installs and npm lists, from its rules.
t_agents_guard() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/guard.py" "$REPO" >"$T/out" 2>&1 || fail "$(cat "$T/out")"
}
