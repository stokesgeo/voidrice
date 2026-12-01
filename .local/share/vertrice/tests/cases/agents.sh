# The owner's ~/.agents/AGENTS.md, as Pi loads it; no live personal home,
# network or credential access. Crush's side is crush_agents (crush.sh).
t_agents_pi_instructions() {
	command -v node >/dev/null 2>&1 || skip 'Node unavailable'
	node "$REPO/.local/share/vertrice/tests/pi-shared-instructions.mjs" "$REPO"
}
