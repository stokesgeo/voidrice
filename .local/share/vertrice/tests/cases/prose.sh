# prose: sites, measures, and targets from one synthetic hand checked against another.
t_prose_measures() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/prose.py" 2>&1 || fail 'prose checks'
}
