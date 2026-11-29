t_hermes_integration() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 -B "$REPO/.local/share/vertrice/tests/hermes-integration.py" || fail 'Hermes integration contracts'
}

t_hermes_bytecode() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 -I -B "$REPO/.local/share/vertrice/tests/hermes-bytecode.py" || fail 'Hermes authenticated bytecode contracts'
}

t_hermes_rebuild() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 -I -B "$REPO/.local/share/vertrice/tests/hermes-rebuild.py" || fail 'Hermes offline rebuild contracts'
}

t_hermes_closure() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 -I -c 'import packaging' >/dev/null 2>&1 || skip 'no qualified packaging module'
	python3 -I -B "$REPO/.local/share/vertrice/tests/hermes-closure.py" || fail 'Hermes lock closure contracts'
}
