# bootstrap: root installs git, the user's home gets Vertrice's files from
# a bare clone, then vertrice-install -y. Here /etc/passwd is $T/passwd and
# the repository is a local "upstream" holding a stub vertrice-install;
# git is real. pkg_add and route are mocks; id says root; su runs the
# command as the user would, with HOME from $T/passwd.

bs_setup() {
	git init -q -b master "$T/upstream"
	mkdir -p "$T/upstream/.local/bin" "$T/upstream/.local/share/openbsd" "$T/upstream/.local/share/darwin"
	printf '/.local/bin/\n/.local/share/openbsd/\n' >"$T/upstream/.local/share/openbsd/sparse-checkout"
	printf 'echo "vertrice-install $*" >>"$VT_STATE/log"\n' >"$T/upstream/.local/bin/vertrice-install"
	echo mac >"$T/upstream/.local/share/darwin/install"
	git -C "$T/upstream" add -A
	git -C "$T/upstream" -c user.name=t -c user.email=t@t commit -q -m upstream
	printf 'root:*:0:0:Charlie &:/root:/bin/ksh\npuffy:*:1000:1000:Puffy:%s:/bin/ksh\n' "$T/puffy" >"$T/passwd"
	mkdir -p "$T/puffy"
	bs=$(derived .local/share/openbsd/bootstrap bootstrap "s|/etc/passwd|$T/passwd|g; s|https://github.com/stokesgeo/voidrice.git|$T/upstream|")
	printf '#!/bin/sh\necho 0\n' >"$T/bin/id"
	cat >"$T/bin/su" <<'EOF'
#!/bin/sh
echo "su $1 $2 $3" >>"$VT_STATE/log"
[ "$1" = -l ] && [ "$3" = -c ] || exit 1
HOME=$(awk -F: -v u="$2" '$1 == u { print $6 }' "$T/passwd") exec sh -c "$4"
EOF
	chmod +x "$T/bin/id" "$T/bin/su"
}

# A fresh machine: the default user is uid 1000; only this system's files
# land in the home.
t_bootstrap_fresh() {
	bs_setup
	"$VT_SH" "$bs" >"$T/out" 2>&1 || fail "bootstrap failed: $(cat "$T/out")"
	eq "git, the user's half, then the install" "route -n get default
pkg_add git
su -l puffy -c
vertrice-install -y" "$(cat "$VT_STATE/log")"
	[ -d "$T/puffy/.local/share/vertrice.git" ] || fail "no bare repository"
	[ -f "$T/puffy/.local/bin/vertrice-install" ] || fail "no checkout"
	[ ! -e "$T/puffy/.local/share/darwin" ] || fail "checked out the Mac's files"
	eq "untracked files hidden" no "$(git --git-dir="$T/puffy/.local/share/vertrice.git" config status.showUntrackedFiles)"
}

# Run again on an installed machine: the home stays as it is, the install
# runs again.
t_bootstrap_again() {
	bs_setup
	"$VT_SH" "$bs" puffy >/dev/null 2>&1 || fail "bootstrap failed"
	echo '# my change' >>"$T/puffy/.local/bin/vertrice-install"
	: >"$VT_STATE/log"
	"$VT_SH" "$bs" puffy >"$T/out" 2>&1 || fail "second run failed: $(cat "$T/out")"
	has "the change kept" 'my change' "$(cat "$T/puffy/.local/bin/vertrice-install")"
	logged '^vertrice-install -y$'
}

# No network: say how to run it again, change nothing.
t_bootstrap_offline() {
	bs_setup
	echo 1 >"$VT_STATE/rc.route"
	VT_SLEEP=0 "$VT_SH" "$bs" >"$T/out" 2>&1 && fail "offline passed"
	has "how to run it again" "run it again: sh $bs puffy" "$(cat "$T/out")"
	notlogged '^pkg_add'
	notlogged '^su'
}

t_bootstrap_no_user() {
	bs_setup
	"$VT_SH" "$bs" nobody >"$T/out" 2>&1 && fail "an unknown user passed"
	has "says so" 'no user nobody' "$(cat "$T/out")"
	notlogged '^pkg_add'
}
