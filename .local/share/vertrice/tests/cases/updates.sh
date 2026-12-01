# vertrice-upgrade (root, with stub syspatch, pkg_add and fw_update),
# vertrice-update --user (a real git home repository), the bar count and
# the popup.

# up_setup RELEASE: a vertrice-upgrade writing to $T/db; syspatch installs
# one patch, then has nothing left (2); pkg_add prints two updates.
up_setup() {
	mkdir -p "$T/db"
	up=$(derived .local/share/openbsd/upgrade.sh vertrice-upgrade \
		"s|/var/db/updates|$T/db/updates|g; s|/bsd.upgrade|$T/bsd.upgrade|g; s|/usr/local/sbin/vertrice-sysupgrade|$T/stager|")
	# sysupgrade stages a snapshot (makes /bsd.upgrade) unless told it is the latest.
	printf '#!/bin/sh\necho sysupgrade "$@" >>"$VT_STATE/log"\n[ -e "$VT_STATE/latest" ] || : >%s/bsd.upgrade\n' "$T" >"$T/bin/sysupgrade"
	chmod +x "$T/bin/sysupgrade"
	bar=$(derived .local/bin/statusbar/sb-updates sb-updates "s|/var/db/updates|$T/db/updates|g")
	printf '#!/bin/sh\n[ "$*" = "-n kern.version" ] && echo "OpenBSD %s (GENERIC.MP) #0" || exec "$VT_MOCKS/sysctl" "$@"\n' "$1" >"$T/bin/sysctl"
	cat >"$T/bin/syspatch" <<'EOF'
#!/bin/sh
echo syspatch "$@" >>"$VT_STATE/log"
[ "$1" = -c ] && { echo 003_libc; exit 0; }
[ -e "$VT_STATE/patched" ] && exit 2
: >"$VT_STATE/patched"; exit 0
EOF
	printf '%s\n' 'quirks-7.140 signed on 2026-09-28T10:00:00Z' 'Adding mpv-0.40.0->0.40.1(pretending)' \
		'mpv-0.40.0->0.40.1 (extracting)(pretending)' 'Adding ffmpeg-7.1p2->7.1p3(pretending)' >"$VT_STATE/out.pkg_add"
	printf '#!/bin/sh\necho fw_update "$@" >>"$VT_STATE/log"\n' >"$T/bin/fw_update"
	chmod +x "$T/bin/sysctl" "$T/bin/syspatch" "$T/bin/fw_update"
}

t_upgrade_release() {
	up_setup 7.8
	"$VT_SH" "$up" || fail "upgrade failed"
	eq "errata until none are left, packages, firmware, then the count" "syspatch
syspatch
pkg_add -u -I
fw_update
syspatch -c
pkg_add -u -I -n -v" "$(cat "$VT_STATE/log")"
	eq "bar" "📦3" "$("$VT_SH" "$bar")"
}

t_upgrade_current_stages() {
	up_setup 8.0-current
	"$VT_SH" "$up" || fail "upgrade failed"
	notlogged '^syspatch'
	logged '^sysupgrade -s -n$'
	notlogged '^pkg_add -u -I$'
	logged '^fw_update'
	eq "count: the reboot" "snapshot staged: reboot to install it" "$(cat "$T/db/updates")"
	"$VT_SH" "$up"
	eq "staged once" 1 "$(grep -c '^sysupgrade' "$VT_STATE/log")"
}

t_upgrade_current_latest() {
	up_setup 8.0-current
	: >"$VT_STATE/latest"
	"$VT_SH" "$up" || fail "upgrade failed"
	logged '^sysupgrade -s -n$'
	logged '^pkg_add -u -I$'
	eq "bar: packages" "📦2" "$("$VT_SH" "$bar")"
}

t_upgrade_current_own_stager() {
	up_setup 8.0-current
	printf '#!/bin/sh\necho stager >>"$VT_STATE/log"\n' >"$T/stager"; chmod +x "$T/stager"
	"$VT_SH" "$up" || fail "upgrade failed"
	logged '^stager$'
	notlogged '^sysupgrade'
}

t_upgrade_check() {
	up_setup 7.8
	"$VT_SH" "$up" --check || fail "check failed"
	eq "only counts" "syspatch -c
pkg_add -u -I -n -v" "$(cat "$VT_STATE/log")"
	: >"$VT_STATE/out.pkg_add"; printf '#!/bin/sh\nexit 0\n' >"$T/bin/syspatch"
	"$VT_SH" "$up" --check
	eq "nothing waiting" "" "$("$VT_SH" "$bar")"
}

t_upgrade_failure() {
	up_setup 7.8
	echo 1 >"$VT_STATE/rc.pkg_add"
	"$VT_SH" "$up" && fail "a failed pkg_add passed"
	logged '^fw_update'
	[ -f "$T/db/updates" ] || fail "no count after a failure"
}

# A home repository as README makes it, from a bare clone of "upstream".
home_repo() {
	git init -q -b master "$T/upstream"
	mkdir -p "$T/upstream/.local/share/openbsd/migrations"
	cp "$REPO/.local/share/openbsd/migrations/run" "$REPO/.local/share/openbsd/migrations/lib" \
		"$REPO/.local/share/openbsd/migrations/retired" "$T/upstream/.local/share/openbsd/migrations/"
	printf '/notes\n/.local/share/openbsd/sparse-checkout\n/.local/share/openbsd/migrations/\n' \
		>"$T/upstream/.local/share/openbsd/sparse-checkout"
	echo one >"$T/upstream/notes"; echo skip >"$T/upstream/other"
	git -C "$T/upstream" add -A
	git -C "$T/upstream" -c user.name=t -c user.email=t@t commit -qm one
	git clone -q --bare "$T/upstream" "$HOME/.local/share/vertrice.git"
	config() { git --git-dir="$HOME/.local/share/vertrice.git" --work-tree="$HOME" "$@"; }
	config show HEAD:.local/share/openbsd/sparse-checkout | config sparse-checkout set --no-cone --stdin
	config checkout -qf
	mkdir -p "$HOME/.local/bin"
	printf '#!/bin/sh\necho "nvim $*" >>"$VT_STATE/log"\n' >"$HOME/.local/bin/nvim"
	chmod +x "$HOME/.local/bin/nvim"
	upstream_commit() {
		echo "$1" >"$T/upstream/notes"
		git -C "$T/upstream" -c user.name=t -c user.email=t@t commit -qam "$1"
	}
}

t_update_user_pulls() {
	command -v git >/dev/null 2>&1 || skip 'no git'
	home_repo
	[ ! -e "$HOME/other" ] || fail "sparse checkout took an unlisted file"
	upstream_commit two
	"$VT_SH" "$REPO/.local/bin/openbsd/vertrice-update" --user >"$T/out" 2>&1 || fail "update failed: $(cat "$T/out")"
	eq "pulled" two "$(cat "$HOME/notes")"
	logged '^nvim --headless \+PlugUpdate --sync \+qa$'
	notlogged 'crush'
}

# The one-shot migrations: run once, recorded, retried; a retired path stops
# the update; the Pi steps move the old layouts (migrations.py).
t_update_migrations() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/migrations.py" 2>&1 || fail 'migration checks'
}

t_update_user_migration_stops_it() {
	command -v git >/dev/null 2>&1 || skip 'no git'
	home_repo
	printf '#!/bin/sh\necho moving\nexit 1\n' >"$T/upstream/.local/share/openbsd/migrations/2000-01-01-fails"
	chmod +x "$T/upstream/.local/share/openbsd/migrations/2000-01-01-fails"
	git -C "$T/upstream" add -A
	git -C "$T/upstream" -c user.name=t -c user.email=t@t commit -qm step
	"$VT_SH" "$REPO/.local/bin/openbsd/vertrice-update" --user >"$T/out" 2>&1 && fail "a failed migration did not stop the update"
	has "says which" '2000-01-01-fails failed' "$(cat "$T/out")"
	notlogged '^nvim'
}

t_update_user_keeps_your_change() {
	command -v git >/dev/null 2>&1 || skip 'no git'
	home_repo
	echo mine >"$HOME/notes"
	upstream_commit two
	"$VT_SH" "$REPO/.local/bin/openbsd/vertrice-update" --user >"$T/out" 2>&1 && fail "overwrote a local change"
	eq "your change kept" mine "$(cat "$HOME/notes")"
	has "git says why" 'notes' "$(cat "$T/out")"
	logged '^nvim'
}

t_updates_bar() {
	mkdir -p "$T/db"
	bar=$(derived .local/bin/statusbar/sb-updates sb-updates "s|/var/db/updates|$T/db/updates|g")
	eq "no file: nothing" "" "$("$VT_SH" "$bar")"
	printf 'a\nb\n' >"$T/db/updates"
	eq "two" "📦2" "$("$VT_SH" "$bar")"
	mkdir -p "$HOME/.local/state/vertrice/notices"
	echo 'crush v0.103.0: the patch does not apply (staying on v0.102.0)' >"$HOME/.local/state/vertrice/notices/crush"
	eq "and one that failed" "📦2 ⚠1" "$("$VT_SH" "$bar")"
	: >"$T/db/updates"
	eq "only the failure" "⚠1" "$("$VT_SH" "$bar")"
}

# sb-popupgrade in a terminal runs vertrice-update; Enter closes it.
t_popupgrade_runs() {
	command -v script >/dev/null 2>&1 || skip "no script(1) to provide a terminal"
	printf '#!/bin/sh\necho "vertrice-update $*" >>"$VT_STATE/log"\n' >"$T/bin/vertrice-update"
	chmod +x "$T/bin/vertrice-update"
	( printf '\n'; "$VT_REAL_SLEEP" 1 ) | pty "$VT_SH $REPO/.local/bin/statusbar/sb-popupgrade" >"$T/tty.out" 2>&1
	logged '^vertrice-update $'
}

t_popupgrade_no_terminal() {
	sb-popupgrade </dev/null
	logged '^xterm -e .*sb-popupgrade$'
	notlogged '^vertrice-update'
}
