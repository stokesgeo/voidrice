# vertrice claude: the session runs on the Claude host in tmux; ssh is the
# mock, so the case checks what would run there.

t_claude_attach() {
	ln -s "$VT_MOCKS/_log" "$T/bin/ssh"
	vertrice claude
	logged "^ssh -t claude-host exec tmux new-session -A -s main \".SHELL -lc 'claude --remote-control main'\"\$"
	VERTRICE_CLAUDE_HOST=disco vertrice claude notes
	logged '^ssh -t disco exec tmux new-session -A -s notes '
	vertrice claude 'x;rm' 2>/dev/null && fail 'took a name with ; in it'
	eq 'bad name: one ssh call per good name' 2 "$(nlogged '^ssh ')"
}

t_claude_ls() {
	ln -s "$VT_MOCKS/_log" "$T/bin/ssh"
	vertrice claude ls
	logged '^ssh claude-host tmux list-sessions'
}
