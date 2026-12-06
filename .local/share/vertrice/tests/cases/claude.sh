# vertrice claude: the session runs on the Claude host in tmux; ssh is the
# mock, so the case checks what would run there.

# The ssh mock; `ssh -G claude-host` answers with HOST as its hostname, as
# ssh does with an alias (claude-host itself: no alias).
ssh_mock() {
	ln -s "$VT_MOCKS/_log" "$T/bin/ssh"
	echo "hostname $1" | fx out.ssh
}

t_claude_attach() {
	ssh_mock claude.example.org
	vertrice claude
	logged '^ssh -G claude-host$'
	# Keepalives; new sessions in ~/Work (trusted: no question at start);
	# tmux -u for Claude's glyphs.
	logged '^ssh -t -o ServerAliveInterval=15 -o ServerAliveCountMax=2 claude-host cd Work && exec tmux -u new-session -A -s main '
	# Run the line as the host would, with stand-ins for tmux and the
	# login shell: claude gets its settings (the bell) as one JSON word.
	remote=$(sed -n 's/^ssh -t .* claude-host //p' "$VT_STATE/log")
	printf '#!/bin/sh\nshift 5; exec "$@"\n' >"$T/bin/tmux"
	printf '#!/bin/sh\n[ "$1" = -lc ] && exec %s -c "$2"\n' "$VT_SH" >"$T/bin/loginsh"
	printf '#!/bin/sh\nfor a; do echo "$a"; done\n' >"$T/bin/claude"
	chmod +x "$T/bin/tmux" "$T/bin/loginsh" "$T/bin/claude"
	mkdir Work
	eq 'claude, as the host runs it' '--remote-control
main
--settings
{"preferredNotifChannel":"terminal_bell"}' "$(SHELL=$T/bin/loginsh "$VT_SH" -c "$remote" 2>&1)"
	VERTRICE_CLAUDE_HOST=disco vertrice claude notes
	logged '^ssh -t .* disco cd Work && exec tmux -u new-session -A -s notes '
	vertrice claude 'x;rm' 2>/dev/null && fail 'took a name with ; in it'
	eq 'bad name: one ssh call per good name' 2 "$(nlogged '^ssh -t ')"
}

t_claude_ls() {
	ssh_mock claude.example.org
	vertrice claude ls
	logged '^ssh claude-host tmux list-sessions'
}

t_claude_no_alias() {
	ssh_mock claude-host
	for verb in '' ls; do
		vertrice claude $verb 2>"$T/err" && fail "claude $verb ran without the alias"
		has "claude $verb says what to add" 'add "Host claude-host"' "$(cat "$T/err")"
	done
	notlogged '^ssh (-t .*)?claude-host'
	VERTRICE_CLAUDE_HOST=claude-host vertrice claude ls
	logged '^ssh claude-host tmux list-sessions'
}

# sb-claude: the scratchpad marked urgent (Claude's bell) shows in the bar,
# and the first time also as a notice.
t_sb_claude() {
	mkdir -p "$HOME/.cache"
	ln -s "$VT_MOCKS/_log" "$T/bin/xprop"
	eq 'no scratchpad: nothing' '' "$(sb-claude)"
	notlogged '^xprop'
	echo "0x5 spclaude 0" >"$VT_STATE/windows"
	printf 'WM_HINTS(WM_HINTS):\n\t\tClient accepts input or input focus: True\n' | fx out.xprop
	eq 'not urgent: nothing' '' "$(sb-claude)"
	logged '^xprop -id 0x5 WM_HINTS$'
	printf 'WM_HINTS(WM_HINTS):\n\t\tClient accepts input or input focus: True\n\t\tThe urgency hint bit is set\n' | fx out.xprop
	eq 'urgent: Claude waits' '🔔Claude' "$(sb-claude)"
	eq 'still urgent: still shown' '🔔Claude' "$(sb-claude)"
	eq 'one notice per wait' 1 "$(nlogged '^notify-send 🔔 Claude waits')"
	printf 'WM_HINTS(WM_HINTS):\n' | fx out.xprop
	sb-claude >/dev/null
	printf 'WM_HINTS(WM_HINTS):\n\t\tThe urgency hint bit is set\n' | fx out.xprop
	sb-claude >/dev/null
	eq 'a new wait, a new notice' 2 "$(nlogged '^notify-send 🔔 Claude waits')"
	BLOCK_BUTTON=1 sb-claude >/dev/null
	logged '^xdotool windowactivate 0x5$'
}
