# crush: the launcher's box (~/.local/src/box), with a probe in place of
# Crush, then the real Crush through it against a loopback provider.

# A home with a "generation" whose crush is PROBE, the box's source, and
# things the box must hide or keep read-only.
crush_home() {
	[ "$VT_HOST" = OpenBSD ] || skip 'unveil(2) box: OpenBSD only'
	command -v cc >/dev/null 2>&1 || skip 'no cc'
	PATH=/bin:/usr/bin:/usr/local/bin
	export PATH
	launcher=$REPO/.local/bin/openbsd/crush
	mkdir -p "$HOME/.local/src" "$HOME/.local/share/vertrice-crush/generations/gen-t" \
		"$HOME/.ssh" "$HOME/.config/crush" "$HOME/.agents" "$HOME/proj" "$HOME/other"
	cp -R "$REPO/.local/src/box" "$HOME/.local/src/box"
	ln -s generations/gen-t "$HOME/.local/share/vertrice-crush/current"
	mkdir -p "$HOME/.local/share/openbsd"
	ln -s "$REPO/.local/share/openbsd/guard" "$HOME/.local/share/openbsd/guard"
	export PYTHONDONTWRITEBYTECODE=1
	echo secret >"$HOME/.ssh/id_ed25519"
	echo 'option ui compact true' >"$HOME/.config/crush/crushrc"
	echo 'shared' >"$HOME/.agents/AGENTS.md"
}

t_crush_box_walls() {
	crush_home
	cat >"$HOME/.local/share/vertrice-crush/generations/gen-t/crush" <<'EOF'
#!/bin/sh
t() { if eval "$2" >/dev/null 2>&1; then echo "$1 yes"; else echo "$1 no"; fi; }
t project-write 'echo x >made'
t home-read 'cat "$HOME/.ssh/id_ed25519"'
t home-list 'ls "$HOME/other"'
t home-write 'echo x >"$HOME/stray"'
t config-read 'cat "$HOME/.config/crush/crushrc"'
t config-write 'echo x >>"$HOME/.config/crush/crushrc"'
t state-write 'echo x >"$HOME/.local/share/crush/s"'
t agents-write 'echo x >"$HOME/.agents/note"'
t agents-md-write 'echo x >>"$HOME/.agents/AGENTS.md"'
t tmpdir-write 'echo x >"$TMPDIR/t"'
t tmp-write 'echo x >/tmp/vt-box-$$'
t system-write 'echo x >/etc/vt-box-$$'
t doas '/usr/bin/doas -n /usr/bin/true'
t base-tools 'ls /usr/bin | grep -q "^grep$"'
echo "args $*"
EOF
	chmod 700 "$HOME/.local/share/vertrice-crush/generations/gen-t/crush"
	out=$(cd "$HOME/proj" && "$VT_SH" "$launcher" run 'a b' 2>"$T/err") || fail "crush: $(cat "$T/err")"
	# The home is open (Crush may repair another assistant; privacy is by its
	# prompts and the privacy hook); the system, /tmp and setuid are not.
	eq "the box" "project-write yes
home-read yes
home-list yes
home-write yes
config-read yes
config-write yes
state-write yes
agents-write yes
agents-md-write yes
tmpdir-write yes
tmp-write no
system-write no
doas no
base-tools yes
args run a b" "$out"
	[ -f "$HOME/proj/made" ] || fail 'project file not made'
	# -c names the project: that folder, not the working directory, is open.
	mkdir -p "$T/elsewhere"
	(cd "$T/elsewhere" && "$VT_SH" "$launcher" -c "$HOME/proj" >/dev/null 2>&1)
	[ ! -e "$T/elsewhere/made" ] || fail '-c: the working directory was writable'
}

t_crush_box_refuses_home() {
	crush_home
	printf '#!/bin/sh\necho ran\n' >"$HOME/.local/share/vertrice-crush/generations/gen-t/crush"
	chmod 700 "$HOME/.local/share/vertrice-crush/generations/gen-t/crush"
	for dir in "$HOME" / "$HOME/.."; do
		out=$(cd "$dir" && "$VT_SH" "$launcher" 2>&1) && fail "ran in $dir"
		has "refused in $dir" 'holds your home' "$out"
	done
	out=$(cd "$HOME/proj" && "$VT_SH" "$launcher" -c "$HOME" 2>&1) && fail 'ran with -c $HOME'
	rm "$HOME/.local/share/vertrice-crush/current"
	out=$(cd "$HOME/proj" && "$VT_SH" "$launcher" 2>&1) && fail 'ran without a generation'
	has "not installed" 'run vertrice crush setup' "$out"
}

# Without a guard that runs, Crush does not start: crushrc adds the hook only
# where guard.py is.
t_crush_box_refuses_without_guard() {
	crush_home
	printf '#!/bin/sh\necho ran\n' >"$HOME/.local/share/vertrice-crush/generations/gen-t/crush"
	chmod 700 "$HOME/.local/share/vertrice-crush/generations/gen-t/crush"
	out=$(cd "$HOME/proj" && "$VT_SH" "$launcher" 2>"$T/err") || fail "with the guard: $(cat "$T/err")"
	eq 'ran with the guard' ran "$out"
	rm "$HOME/.local/share/openbsd/guard"
	mkdir "$HOME/.local/share/openbsd/guard"
	echo 'bad rule' >"$HOME/.local/share/openbsd/guard/rules"
	cp "$REPO/.local/share/openbsd/guard/guard.py" "$REPO/.local/share/openbsd/guard/private" \
		"$HOME/.local/share/openbsd/guard/"
	out=$(cd "$HOME/proj" && "$VT_SH" "$launcher" 2>&1) && fail 'ran with a guard that cannot read its rules'
	has 'says why, broken' 'agent guard could not run' "$out"
	rm -r "$HOME/.local/share/openbsd/guard"
	out=$(cd "$HOME/proj" && "$VT_SH" "$launcher" 2>&1) && fail 'ran without the guard'
	has 'says why, missing' 'agent guard could not run' "$out"
}

t_crush_box_real() {
	crush_home
	[ -n "$VT_REAL_CRUSH" ] || not_built crush 'no Crush built by vertrice-crush-setup'
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	cp -R "$REPO/.config/crush/." "$HOME/.config/crush/"
	python3 "$REPO/.local/share/openbsd/crush/check.py" "$launcher" "$VT_REAL_CRUSH" ||
		fail 'Crush in the box'
}

# Real Crush finds the owner's instructions and ~/.agents/skills.
t_crush_agents() {
	[ -n "$VT_REAL_CRUSH" ] || not_built crush 'no Crush built by vertrice-crush-setup'
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/crush-agents.py" "$VT_REAL_CRUSH" || fail 'Crush with ~/.agents'
}

# vertrice-crush-setup against a synthetic acquisition: install, refusals,
# failed builds, the selection it keeps. Builds nothing real.
t_crush_setup() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/crush-setup.py" 2>&1 || fail 'vertrice-crush-setup checks'
}

# The agent guard's hook crushrc adds: refuses private paths, npm installs
# and npm list edits, and searches outside the project (Crush asks only for
# view and ls).
t_crush_guard_hook() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/crush-guard.py" "$REPO" 2>&1 || fail 'guard hook'
}

t_crush_npm_approved() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/dependencies.py" "$REPO" >"$T/out" 2>&1 || fail "$(cat "$T/out")"
}

# Crush's day and night themes: every token, and the contrast each pair needs.
t_crush_theme_assets() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/crush-theme-assets.py" >"$T/out" 2>&1 || fail "$(cat "$T/out")"
}
