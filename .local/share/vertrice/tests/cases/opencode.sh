t_opencode_retained_handoff() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	experiment=$REPO/.local/share/vertrice/experiments/opencode-openbsd
	"$VT_SH" -n "$experiment/installed/opencode" || fail 'OpenCode launcher sh syntax'
	"$VT_KSH" -n "$experiment/installed/opencode" || fail 'OpenCode launcher ksh syntax'
	PYTHONDONTWRITEBYTECODE=1 python3 "$experiment/installed/test_retained.py" -v || fail 'OpenCode synthetic retained handoff checks'
}
