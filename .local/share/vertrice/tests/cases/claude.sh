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
	logged "^ssh -t claude-host exec tmux new-session -A -s main \".SHELL -lc 'claude --remote-control main'\"\$"
	VERTRICE_CLAUDE_HOST=disco vertrice claude notes
	logged '^ssh -t disco exec tmux new-session -A -s notes '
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
	notlogged '^ssh (-t )?claude-host'
	VERTRICE_CLAUDE_HOST=claude-host vertrice claude ls
	logged '^ssh claude-host tmux list-sessions'
}
