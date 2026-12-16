# What the assistants' real-binary cases share.

# not_built TOOL WHY: the case needs TOOL as its setup installed it, and
# there is none. Where the setup left a notice ($VT_REAL_NOTICES/TOOL: it
# tried and failed), the case fails, quoting it; otherwise it is skipped.
not_built() {
	[ -n "${VT_REAL_NOTICES:-}" ] && [ -s "$VT_REAL_NOTICES/$1" ] &&
		fail "$2; the setup says: $(cat "$VT_REAL_NOTICES/$1")"
	skip "$2"
}
