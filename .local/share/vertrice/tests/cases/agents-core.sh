# Shared core; no live personal home, harness, network or credential access.
t_agents_core() {
	node "$REPO/.local/share/vertrice/tests/agents-core.mjs" "$REPO"
}
t_agents_generated() {
	node "$REPO/.local/share/vertrice/tests/agents-generated.mjs" "$REPO"
}
t_agents_pi() {
	node "$REPO/.local/share/vertrice/tests/agents-pi.mjs" "$REPO"
}
t_agents_crush() {
	[ -n "$VT_REAL_CRUSH" ] || skip 'no Crush (system or packaged)'
	python3 "$REPO/.local/share/vertrice/tests/agents-crush.py" "$VT_REAL_CRUSH"
}
t_agents_crush_continuity() {
	[ -n "$VT_REAL_CRUSH" ] || skip 'no Crush (system or packaged)'
	python3 "$REPO/.local/share/vertrice/tests/agents-crush-continuity.py" "$VT_REAL_CRUSH"
}
t_agents_crush_hook_config() {
	[ -n "$VT_REAL_CRUSH" ] || skip 'no Crush (system or packaged)'
	python3 "$REPO/.local/share/vertrice/tests/agents-crush-hook-config.py" "$VT_REAL_CRUSH"
}
t_agents_session_context() {
	python3 "$REPO/.local/share/vertrice/tests/agents-session-context.py"
}
t_agents_crush_identity() {
	[ -n "$VT_REAL_CRUSH" ] || skip 'no Crush (system or packaged)'
	python3 "$REPO/.local/share/vertrice/tests/agents-crush-identity.py" "$VT_REAL_CRUSH"
}
t_agents_native_pi() {
	[ -n "${VERTRICE_TEST_PI_PACKAGE:-}" ] || skip 'explicit installed Pi package required'
	node "$REPO/.local/share/vertrice/tests/agents-native-pi.mjs" "$VERTRICE_TEST_PI_PACKAGE"
}
