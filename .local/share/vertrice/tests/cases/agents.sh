# The owner's ~/.agents/AGENTS.md and skills, as Pi and Crush load them; no
# live personal home, network or credential access.
t_agents_pi_instructions() {
	command -v node >/dev/null 2>&1 || skip 'Node unavailable'
	node "$REPO/.local/share/vertrice/tests/pi-shared-instructions.mjs" "$REPO"
}
t_agents_crush() {
	[ -n "$VT_REAL_CRUSH" ] || skip 'no Crush (system or packaged)'
	python3 "$REPO/.local/share/vertrice/tests/agents-crush.py" "$VT_REAL_CRUSH"
}
t_agents_crush_continuity() {
	[ -n "$VT_REAL_CRUSH" ] || skip 'no Crush (system or packaged)'
	python3 "$REPO/.local/share/vertrice/tests/agents-crush-continuity.py" "$VT_REAL_CRUSH"
}
