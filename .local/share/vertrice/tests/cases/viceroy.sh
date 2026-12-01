# vertrice-viceroy: answers an agent's question while the owner is away, and
# keeps every question and answer, and each clash between practice and the
# owner's values, for the owner to check. A stand-in pi records its arguments
# and answers.

viceroy() { "$VT_SH" "$REPO/.local/bin/vertrice-viceroy" "$@"; }

t_viceroy() {
	mkdir -p "$T/bin" "$HOME/.agents/skills/decisions"
	: >"$HOME/.agents/VALUES.md"; : >"$HOME/.agents/skills/decisions/SKILL.md"
	printf '#!/bin/sh\nprintf "%%s\\n" "$@" >"%s/args"\nprintf "No\\nDecided by: simplicity\\n"\n' "$T" >"$T/bin/pi"
	chmod +x "$T/bin/pi"
	out=$(XDG_STATE_HOME=$T/state viceroy 'Add left-pad from npm?' Yes No) || fail 'no answer'
	eq 'prints the answer' 'No
Decided by: simplicity' "$out"
	has 'the model gets the question' 'Question: Add left-pad from npm?' "$(cat "$T/args")"
	has 'and the options' '- Yes' "$(cat "$T/args")"
	has 'and no extensions (no hooks of its own)' '--no-extensions' "$(cat "$T/args")"
	has 'the answer is kept for the owner' 'A: No' "$(cat "$T/state/agents/viceroy/viceroy.md")"
	XDG_STATE_HOME=$T/state viceroy 'Second?' >/dev/null || fail 'second question'
	has 'past answers go to the next question' 'Add left-pad from npm?' "$(cat "$T/args")"
	eq 'a plain answer is not a clash' '' "$(cat "$T/state/agents/viceroy/viceroy-clashes.md")"
	printf '#!/bin/sh\nprintf "OWNER: OAuth or app passwords?\\nTrade-off: x\\nPractice: y\\nCause: values: z\\n"\n' >"$T/bin/pi"
	XDG_STATE_HOME=$T/state viceroy 'Mail sign-in?' >/dev/null || fail 'clash question'
	has 'a raised clash is kept for the owner' 'Q: Mail sign-in?' "$(cat "$T/state/agents/viceroy/viceroy-clashes.md")"
	printf '#!/bin/sh\nexit 0\n' >"$T/bin/pi"
	XDG_STATE_HOME=$T/state viceroy 'Third?' >/dev/null 2>&1 && fail 'an empty answer passed'
	return 0
}

t_viceroy_prose_question() {
	command -v node >/dev/null 2>&1 || skip 'Node unavailable'
	node "$REPO/.local/share/vertrice/tests/pi-viceroy.mjs" "$REPO" >"$T/out" 2>&1 || fail "$(cat "$T/out")"
}
