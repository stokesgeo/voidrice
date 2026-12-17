# vertrice-upgrade (root, with stub syspatch, pkg_add and fw_update),
# vertrice-update --user (a real git home repository), the bar count and
# the popup.

# up_setup RELEASE: a vertrice-upgrade writing to $T/db; syspatch installs
# one patch, then has nothing left (2); pkg_add prints two updates.
up_setup() {
	release=$1
	mkdir -p "$T/db"
	up=$(derived .local/share/openbsd/upgrade.sh vertrice-upgrade \
		"s|/var/db/updates|$T/db/updates|g; s|/var/db/vertrice|$T/db/vertrice|g; s|/bsd.upgrade|$T/bsd.upgrade|g; s|/usr/local/sbin/vertrice-sysupgrade|$T/stager|; s|/dev/ws|$T/dev/ws|g; s|\"/dev/\"|\"$T/dev/\"|")
	# Nobody has touched the keyboard, the mouse or the one login for an hour.
	mkdir -p "$T/dev"
	touch "$T/dev/wskbd" "$T/dev/wsmouse" "$T/dev/ttyp0"
	touch -a -t 202601010000 "$T/dev/wskbd" "$T/dev/wsmouse" "$T/dev/ttyp0"
	echo 'puffy    ttyp0    Nov 30 01:02' >"$VT_STATE/who"
	# Root on a plain disk: no softraid volumes.
	: >"$VT_STATE/bioctl"
	# sysupgrade stages a snapshot (makes /bsd.upgrade, 0700) unless told it is the latest.
	printf '#!/bin/sh\necho sysupgrade "$@" >>"$VT_STATE/log"\n[ -e "$VT_STATE/latest" ] || { : >%s/bsd.upgrade; chmod 700 %s/bsd.upgrade; }\n' "$T" "$T" >"$T/bin/sysupgrade"
	chmod +x "$T/bin/sysupgrade"
	bar=$(derived .local/bin/statusbar/sb-updates sb-updates "s|/var/db/updates|$T/db/updates|g; s|/var/db/vertrice|$T/db/vertrice|g")
	# A kernel the project built; kernel USER@HOST makes it someone else's.
	kernel deraadt@amd64.openbsd.org
	printf '#!/bin/sh\n[ "$*" = "-n kern.version" ] && cat "$VT_STATE/kern.version" || exec "$VT_MOCKS/sysctl" "$@"\n' >"$T/bin/sysctl"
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

# kernel USER@HOST: kern.version for the release up_setup was given.
kernel() {
	printf 'OpenBSD %s (GENERIC.MP) #167: Mon Nov 24 03:12:45 MST 2026\n    %s:/usr/src/sys/arch/amd64/compile/GENERIC.MP\n' \
		"$release" "$1" >"$VT_STATE/kern.version"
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

# In use (the mouse moved just now): staged, packages wait, the bar says why.
t_upgrade_current_busy() {
	up_setup 8.0-current
	touch -a "$T/dev/wsmouse"
	"$VT_SH" "$up" || fail "upgrade failed"
	notlogged '^syspatch'
	logged '^sysupgrade -s -n$'
	notlogged '^reboot'
	notlogged '^pkg_add -u -I$'
	logged '^fw_update'
	has "count: why it waits" 'snapshot waiting: the machine was in use at' "$(cat "$T/db/updates")"
	[ ! -e "$T/db/vertrice/updated" ] || fail "a waiting snapshot counted as updated"
	"$VT_SH" "$up"
	eq "staged once" 1 "$(grep -c '^sysupgrade' "$VT_STATE/log")"
	"$VT_SH" "$up" --check
	has "the check keeps why" 'snapshot waiting' "$(cat "$T/db/updates")"
	eq "bar" "📦1" "$("$VT_SH" "$bar")"
}

# A logged-in terminal typed in just now is in use too.
t_upgrade_current_busy_terminal() {
	up_setup 8.0-current
	touch -a "$T/dev/ttyp0"
	"$VT_SH" "$up" || fail "upgrade failed"
	notlogged '^reboot'
}

# Idle at night: stage, then reboot; the boot installs it.
t_upgrade_current_idle_installs() {
	up_setup 8.0-current
	"$VT_SH" "$up" || fail "upgrade failed"
	eq "stage, look for a CRYPTO root, then reboot" "sysupgrade -s -n
bioctl softraid0
reboot " "$(cat "$VT_STATE/log")"
}

# Root on a softraid CRYPTO volume (the mocks' default: / on sd1a, sd1
# CRYPTO): its boot asks for the passphrase, so even idle it never reboots;
# the snapshot waits for the owner's reboot and the bar says so.
t_upgrade_current_crypto() {
	up_setup 8.0-current
	rm "$VT_STATE/bioctl"
	"$VT_SH" "$up" || fail "upgrade failed"
	logged '^sysupgrade -s -n$'
	notlogged '^reboot'
	notlogged '^pkg_add -u -I$'
	eq "count" "snapshot staged: reboot to install it" "$(head -n 1 "$T/db/updates")"
	eq "bar" "📦1" "$("$VT_SH" "$bar")"
	: >"$VT_STATE/log"
	"$VT_SH" "$up" || fail "upgrade failed"
	notlogged '^sysupgrade'
	notlogged '^reboot'
}

# A CRYPTO volume that is not root's does not stop the reboot.
t_upgrade_current_crypto_other() {
	up_setup 8.0-current
	fx bioctl <<'EOF2'
Volume      Status               Size Device
softraid0 0 Online       256060162048 sd3     CRYPTO
          0 Online       256060162048 0:0.0   noencl <sd2a>
EOF2
	"$VT_SH" "$up" || fail "upgrade failed"
	logged '^reboot'
}

# No X and nobody logged in is idle.
t_upgrade_current_nobody() {
	up_setup 8.0-current
	rm -f "$T/dev/wskbd" "$T/dev/wsmouse" "$VT_STATE/who"
	"$VT_SH" "$up" || fail "upgrade failed"
	logged '^reboot'
}

# A snapshot that waited a night installs the next idle one, unfetched again.
t_upgrade_current_waited() {
	up_setup 8.0-current
	touch -a "$T/dev/wsmouse"
	"$VT_SH" "$up"
	touch -a -t 202601010000 "$T/dev/wsmouse"
	: >"$VT_STATE/log"
	"$VT_SH" "$up" || fail "upgrade failed"
	eq "only the reboot" "bioctl softraid0
reboot " "$(cat "$VT_STATE/log")"
	[ ! -e "$T/db/vertrice/busy" ] || fail "still says it waits"
}

t_upgrade_current_latest() {
	up_setup 8.0-current
	: >"$VT_STATE/latest"
	"$VT_SH" "$up" || fail "upgrade failed"
	logged '^sysupgrade -s -n$'
	notlogged '^reboot'
	logged '^pkg_add -u -I$'
	eq "bar: packages" "📦2" "$("$VT_SH" "$bar")"
	grep -Eq '^20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[+-][0-9]{4}$' "$T/db/vertrice/updated" ||
		fail "no heartbeat: $(cat "$T/db/vertrice/updated" 2>&1)"
}

# The machine's own stager is run with no arguments, must leave
# /bsd.upgrade and not reboot; the reboot is ours.
t_upgrade_current_own_stager() {
	up_setup 8.0-current
	printf '#!/bin/sh
echo stager "$@" >>"$VT_STATE/log"
: >%s/bsd.upgrade; chmod 700 %s/bsd.upgrade
' "$T" "$T" >"$T/stager"; chmod +x "$T/stager"
	"$VT_SH" "$up" || fail "upgrade failed"
	eq "stager, then reboot" "stager
bioctl softraid0
reboot " "$(cat "$VT_STATE/log")"
}

# A kernel built here (the X210AI's) and no vertrice-sysupgrade: the stock
# bsd.rd could hang the machine, so no snapshot; packages go ahead and the
# bar says why.
t_upgrade_current_local_kernel() {
	up_setup 8.0-current
	kernel root@x210.home.arpa
	"$VT_SH" "$up" || fail "upgrade failed"
	notlogged '^sysupgrade'
	notlogged '^reboot'
	logged '^pkg_add -u -I$'
	has "count: why" 'snapshot not staged: locally built kernel and no vertrice-sysupgrade' "$(cat "$T/db/updates")"
	eq "bar: a warning and the packages" "📦2 ⚠1" "$("$VT_SH" "$bar")"
}

# With its own stager, a kernel built here gets its snapshot.
t_upgrade_current_local_kernel_stager() {
	up_setup 8.0-current
	kernel root@x210.home.arpa
	printf '#!/bin/sh\necho stager >>"$VT_STATE/log"\n: >%s/bsd.upgrade; chmod 700 %s/bsd.upgrade\n' "$T" "$T" >"$T/stager"
	chmod +x "$T/stager"
	"$VT_SH" "$up" || fail "upgrade failed"
	eq "stager, then reboot" "stager
bioctl softraid0
reboot " "$(cat "$VT_STATE/log")"
}

# A snapshot the boot did not install: the installer removes /bsd.upgrade
# as it starts, so one still there after the reboot never ran. The CRYPTO
# root's loader cannot take x off it, so it is still 0700, and the kernel
# is the one that staged it. No reboot and no new snapshot until a run by
# hand; packages go ahead and the bar says why.
t_upgrade_current_not_installed() {
	up_setup 8.0-current
	rm "$VT_STATE/bioctl"
	"$VT_SH" "$up" || fail "upgrade failed"
	[ -x "$T/bsd.upgrade" ] || fail "nothing staged"
	: >"$VT_STATE/log"
	"$VT_SH" "$up" --boot || fail "boot run failed"
	notlogged '^sysupgrade'
	logged '^pkg_add -u -I$'
	[ ! -e "$T/bsd.upgrade" ] || fail "the failed snapshot is still there"
	has "count: it did not install" 'the staged snapshot did not install' "$(cat "$T/db/updates")"
	eq "bar: a warning and the packages" "📦2 ⚠1" "$("$VT_SH" "$bar")"
	: >"$VT_STATE/log"
	"$VT_SH" "$up" || fail "upgrade failed"
	notlogged '^sysupgrade'
	notlogged '^reboot'
	# By hand, in a terminal: the hold goes and the snapshot is staged again.
	: >"$VT_STATE/log"
	pty "$VT_SH $up" >"$T/tty.out" 2>&1 || fail "upgrade by hand failed"
	logged '^sysupgrade -s -n$'
	[ ! -e "$T/db/vertrice/hold" ] || fail "the hold is still there"
}

# Staged and still executable: as before, reboot into it.
t_upgrade_current_staged_reboots() {
	up_setup 8.0-current
	: >"$T/bsd.upgrade"; chmod 700 "$T/bsd.upgrade"
	"$VT_SH" "$up" || fail "upgrade failed"
	eq "only the reboot" "bioctl softraid0
reboot " "$(cat "$VT_STATE/log")"
}

# The boot installed it: the installer removed /bsd.upgrade and a new kernel
# runs. No hold; the next night stages the next snapshot.
t_upgrade_current_installed() {
	up_setup 8.0-current
	"$VT_SH" "$up" || fail "upgrade failed"
	rm "$T/bsd.upgrade"
	printf 'OpenBSD 8.0-current (GENERIC.MP) #168: Tue Dec 15 03:12:45 MST 2026\n    deraadt@amd64.openbsd.org:/usr/src/sys/arch/amd64/compile/GENERIC.MP\n' >"$VT_STATE/kern.version"
	"$VT_SH" "$up" --boot || fail "boot run failed"
	[ ! -e "$T/db/vertrice/hold" ] || fail "held after an upgrade: $(cat "$T/db/vertrice/hold")"
	hasnt "count: no warning" 'did not install' "$(cat "$T/db/updates")"
	: >"$VT_STATE/log"
	"$VT_SH" "$up" || fail "upgrade failed"
	logged '^sysupgrade -s -n$'
}

# After the reboot (root's @reboot): packages and firmware once the network
# is up, never a new snapshot; the heartbeat.
t_upgrade_boot() {
	up_setup 8.0-current
	mkdir -p "$T/db/vertrice"; echo 'snapshot waiting: old' >"$T/db/vertrice/busy"
	"$VT_SH" "$up" --boot || fail "boot run failed"
	logged '^route -n get default$'
	notlogged '^sysupgrade'
	notlogged '^reboot'
	logged '^pkg_add -u -I$'
	logged '^fw_update'
	[ -s "$T/db/vertrice/updated" ] || fail "no heartbeat"
	[ ! -e "$T/db/vertrice/busy" ] || fail "still says it waits"
	[ -e "$T/db/vertrice/boot-done" ] || fail "root's boot run did not say it ended"
}

t_upgrade_boot_offline() {
	up_setup 8.0-current
	echo 1 >"$VT_STATE/rc.route"
	VT_SLEEP=0 "$VT_SH" "$up" --boot || fail "offline is not a failure"
	eq "waited 5 minutes" 61 "$(grep -c '^route' "$VT_STATE/log")"
	notlogged '^pkg_add'
	notlogged '^fw_update'
	[ ! -e "$T/db/vertrice/updated" ] || fail "heartbeat without an update"
	[ -e "$T/db/vertrice/boot-done" ] || fail "offline, it must still say it ended"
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
	mkdir -p "$T/db/vertrice"; echo 2026-11-01T03:31:00+0000 >"$T/db/vertrice/updated"
	echo 1 >"$VT_STATE/rc.pkg_add"
	"$VT_SH" "$up" && fail "a failed pkg_add passed"
	logged '^fw_update'
	[ -f "$T/db/updates" ] || fail "no count after a failure"
	eq "heartbeat untouched" 2026-11-01T03:31:00+0000 "$(cat "$T/db/vertrice/updated")"
	has "the count says so" 'update failed at ' "$(head -n 1 "$T/db/updates")"
	has "and what" ': pkg_add (root' "$(head -n 1 "$T/db/updates")"
	"$VT_SH" "$up" --check
	has "the check keeps it" 'update failed' "$(cat "$T/db/updates")"
	eq "bar: a warning, not an update" "📦3 ⚠1" "$("$VT_SH" "$bar")"
	rm "$VT_STATE/rc.pkg_add"
	"$VT_SH" "$up" || fail "upgrade failed"
	hasnt "a good run clears it" 'update failed' "$(cat "$T/db/updates")"
	[ "$(cat "$T/db/vertrice/updated")" != 2026-11-01T03:31:00+0000 ] || fail "heartbeat not renewed"
}

t_upgrade_release_heartbeat() {
	up_setup 7.8
	"$VT_SH" "$up" || fail "upgrade failed"
	[ -s "$T/db/vertrice/updated" ] || fail "no heartbeat"
	eq "fresh: no warning" "📦3" "$("$VT_SH" "$bar")"
	touch -m -t 202601010000 "$T/db/vertrice/updated"
	"$VT_SH" "$up" --check
	# Still old after the check: the check only counts.
	eq "bar: stale" "📦3 ⚠1" "$("$VT_SH" "$bar")"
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
	mkdir -p "$HOME/.local/bin/openbsd"
	for s in pi crush hermes opencode lsp; do
		ln -s "$VT_MOCKS/_log" "$HOME/.local/bin/openbsd/vertrice-$s-setup"
	done
	printf '#!/bin/sh\necho "nvim $*" >>"$VT_STATE/log"\n' >"$HOME/.local/bin/nvim"
	chmod +x "$HOME/.local/bin/nvim"
	# vertrice-update sets its own PATH: the mocks it needs go in its way.
	cp "$VT_MOCKS/route" "$VT_MOCKS/sleep" "$HOME/.local/bin/"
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
	logged '^route -n get default$'
	grep -Eq '^20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[+-][0-9]{4}$' "$HOME/.local/state/vertrice/updated" ||
		fail "no heartbeat: $(cat "$HOME/.local/state/vertrice/updated" 2>&1)"
	[ ! -e "$HOME/.local/state/vertrice/notices/update" ] || fail "a notice after success"
	[ ! -e "$HOME/.local/state/vertrice/update.pid" ] || fail "left its pid"
}

# vertrice update with no arguments: the system (doas vertrice-upgrade),
# then yours. A failed system part still lets yours run and record its
# time; the exit status is the system's.
t_update_whole() {
	command -v git >/dev/null 2>&1 || skip 'no git'
	home_repo
	printf '#!/bin/sh\necho "doas $*" >>"$VT_STATE/log"\nexit "$(cat "$VT_STATE/rc.doas" 2>/dev/null || echo 0)"\n' >"$HOME/.local/bin/doas"
	chmod +x "$HOME/.local/bin/doas"
	echo 1 >"$VT_STATE/rc.doas"
	upstream_commit two
	"$VT_SH" "$REPO/.local/bin/openbsd/vertrice-update" >"$T/out" 2>&1
	eq "the system's status" 1 "$?"
	logged '^doas /usr/local/sbin/vertrice-upgrade$'
	eq "yours pulled" two "$(cat "$HOME/notes")"
	logged '^vertrice-pi-setup $'
	logged '^nvim --headless'
	[ -s "$HOME/.local/state/vertrice/updated" ] || fail "no heartbeat for your part"
	[ ! -e "$HOME/.local/state/vertrice/notices/update" ] || fail "your part counted as failed"
	rm "$VT_STATE/rc.doas"
	"$VT_SH" "$REPO/.local/bin/openbsd/vertrice-update" >"$T/out" 2>&1 || fail "update failed: $(cat "$T/out")"
}

# A path upstream adds to sparse-checkout reaches the home on the next
# update: how a new part of Vertrice gets to an installed machine.
t_update_user_new_path() {
	command -v git >/dev/null 2>&1 || skip 'no git'
	home_repo
	echo new >"$T/upstream/added"
	echo /added >>"$T/upstream/.local/share/openbsd/sparse-checkout"
	git -C "$T/upstream" add -A
	git -C "$T/upstream" -c user.name=t -c user.email=t@t commit -qm added
	"$VT_SH" "$REPO/.local/bin/openbsd/vertrice-update" --user >"$T/out" 2>&1 || fail "update failed: $(cat "$T/out")"
	eq "the new path checked out" new "$(cat "$HOME/added" 2>&1)"
	[ ! -e "$HOME/other" ] || fail "an unlisted file came too"
}

# A home with no harness installed yet: the update installs all five.
t_update_user_installs_harnesses() {
	command -v git >/dev/null 2>&1 || skip 'no git'
	home_repo
	"$VT_SH" "$REPO/.local/bin/openbsd/vertrice-update" --user >"$T/out" 2>&1 || fail "update failed: $(cat "$T/out")"
	for s in pi crush hermes opencode lsp; do
		[ ! -e "$HOME/.local/share/vertrice-$s/current" ] || fail "fixture has $s installed"
		logged "^vertrice-$s-setup \$"
	done
}

# A failed setup fails the update; the others still run.
t_update_user_setup_fails() {
	command -v git >/dev/null 2>&1 || skip 'no git'
	home_repo
	echo 1 >"$VT_STATE/rc.vertrice-crush-setup"
	"$VT_SH" "$REPO/.local/bin/openbsd/vertrice-update" --user >"$T/out" 2>&1 && fail "a failed setup passed"
	logged '^vertrice-opencode-setup $'
	logged '^nvim'
	[ -s "$HOME/.local/state/vertrice/notices/update" ] || fail "no notice after a failure"
}

# After a reboot with no network for 5 minutes: nothing tried, nothing failed.
t_update_user_offline() {
	command -v git >/dev/null 2>&1 || skip 'no git'
	home_repo
	echo 1 >"$VT_STATE/rc.route"
	VT_SLEEP=0 "$VT_SH" "$REPO/.local/bin/openbsd/vertrice-update" --user >"$T/out" 2>&1 || fail "offline failed: $(cat "$T/out")"
	notlogged '^nvim'
	[ ! -e "$HOME/.local/state/vertrice/updated" ] || fail "heartbeat without an update"
	[ ! -e "$HOME/.local/state/vertrice/notices/update" ] || fail "offline is not a failure"
}

# After a reboot the owner's part waits for root's (boot-done newer than
# the boot), then goes ahead; after 15 minutes it goes ahead anyway.
boot_update() {
	home_repo
	cp "$VT_MOCKS/sysctl" "$HOME/.local/bin/"
	# GNU stat (the Linux lane) reads -f as file-system mode: a stand-in
	# answers vertrice-update's BSD stat -f %m FILE with stat -c %Y FILE.
	if stat -c %Y / >/dev/null 2>&1; then
		printf '#!/bin/sh
[ "$1 $2" = "-f %%m" ] && exec /usr/bin/stat -c %%Y "$3"
exec /usr/bin/stat "$@"
' >"$HOME/.local/bin/stat"
		chmod +x "$HOME/.local/bin/stat"
	fi
	setsysctl kern.boottime $(($(date +%s) - 60))
	mkdir -p "$T/db/vertrice"
	touch -m -t 202601010000 "$T/db/vertrice/boot-done"
	upd=$(derived .local/bin/openbsd/vertrice-update vertrice-update "s|/var/db/vertrice|$T/db/vertrice|g")
}

t_update_user_boot_waits() {
	command -v git >/dev/null 2>&1 || skip 'no git'
	boot_update
	# Root finishes during the first wait.
	printf '#!/bin/sh\necho "sleep $*" >>"$VT_STATE/log"\ntouch %s/db/vertrice/boot-done\n' "$T" >"$HOME/.local/bin/sleep"
	"$VT_SH" "$upd" --user --boot >"$T/out" 2>&1 || fail "boot update failed: $(cat "$T/out")"
	eq "waited once" 1 "$(nlogged '^sleep')"
	logged '^nvim'
	[ ! -e "$HOME/.local/state/vertrice/notices/boot-wait" ] || fail "a notice after root finished"
}

t_update_user_boot_timeout() {
	command -v git >/dev/null 2>&1 || skip 'no git'
	boot_update
	printf '#!/bin/sh\necho "sleep $*" >>"$VT_STATE/log"\n' >"$HOME/.local/bin/sleep"
	"$VT_SH" "$upd" --user --boot >"$T/out" 2>&1 || fail "a timeout is not a failure: $(cat "$T/out")"
	eq "waited 15 minutes" 180 "$(nlogged '^sleep 5$')"
	logged '^nvim'
	has "a notice" 'went ahead' "$(cat "$HOME/.local/state/vertrice/notices/boot-wait")"
	[ -s "$HOME/.local/state/vertrice/updated" ] || fail "no heartbeat"
	[ ! -e "$HOME/.local/state/vertrice/notices/update" ] || fail "counted as a failure"
}

# Nights the machine slept through are logged once, at the next boot or
# nightly run, and the newest is a notice until the next nightly run. A run
# by hand is not the nightly one. Times are from 2026-12-01 00:00 UTC.
t_update_user_missed_night() {
	command -v git >/dev/null 2>&1 || skip 'no git'
	boot_update
	touch "$T/db/vertrice/boot-done"
	cp "$VT_MOCKS/date" "$HOME/.local/bin/"
	s=$HOME/.local/state/vertrice day=86400 n=13800	# 03:50
	# VT_SLEEP: a wait here could only slow the case, not change it.
	at() {
		_t=$1; shift
		TZ=UTC VT_SLEEP=0 VT_EPOCH=$((1796083200 + _t)) "$VT_SH" "$upd" --user "$@" >"$T/out" 2>&1 ||
			fail "update --user $* failed: $(cat "$T/out")"
	}
	at "$n" --nightly
	[ ! -e "$s/missed" ] || fail "the first nightly run missed nothing"
	at $((2 * day + 36000)) --boot		# 12-03 10:00, two nights asleep
	eq "both nights" "nightly update did not run on 2026-12-02
nightly update did not run on 2026-12-03" "$(cat "$s/missed")"
	eq "the newest as a notice" "nightly update did not run on 2026-12-03" "$(cat "$s/notices/missed")"
	has "status shows it" 'missed: nightly update did not run on 2026-12-03' \
		"$("$VT_SH" "$REPO/.local/bin/openbsd/vertrice-status")"
	at $((3 * day + n)) --nightly		# 12-04 03:50
	eq "each night once" 2 "$(grep -c . "$s/missed")"
	[ ! -e "$s/notices/missed" ] || fail "the nightly run left the notice"
	at $((4 * day + 36000))			# 12-05 10:00, by hand
	eq "no stamp by hand" $((1796083200 + 3 * day + n)) "$(cat "$s/nightly")"
	[ ! -e "$s/notices/missed" ] || fail "a run by hand looked for missed nights"
	at $((5 * day + n)) --nightly		# 12-06 03:50
	eq "the night before" "nightly update did not run on 2026-12-05" "$(cat "$s/notices/missed")"
	eq "logged" 3 "$(grep -c . "$s/missed")"
}

# The nightly run and the one after a reboot may meet: the second stops.
t_update_user_one_at_a_time() {
	command -v git >/dev/null 2>&1 || skip 'no git'
	home_repo
	mkdir -p "$HOME/.local/state/vertrice"
	echo $$ >"$HOME/.local/state/vertrice/update.pid"
	"$VT_SH" "$REPO/.local/bin/openbsd/vertrice-update" --user >"$T/out" 2>&1
	has "says so" 'already running' "$(cat "$T/out")"
	notlogged '^nvim'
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
	has "a notice for the bar" 'failed at' "$(cat "$HOME/.local/state/vertrice/notices/update")"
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
	[ ! -e "$HOME/.local/state/vertrice/updated" ] || fail "heartbeat after a failure"
	[ -s "$HOME/.local/state/vertrice/notices/update" ] || fail "no notice after a failure"
}

t_updates_bar() {
	mkdir -p "$T/db"
	bar=$(derived .local/bin/statusbar/sb-updates sb-updates "s|/var/db/updates|$T/db/updates|g; s|/var/db/vertrice|$T/db/vertrice|g")
	eq "no file: nothing" "" "$("$VT_SH" "$bar")"
	printf 'a\nb\n' >"$T/db/updates"
	eq "two" "📦2" "$("$VT_SH" "$bar")"
	mkdir -p "$HOME/.local/state/vertrice/notices"
	echo 'crush v0.103.0: the patch does not apply (staying on v0.102.0)' >"$HOME/.local/state/vertrice/notices/crush"
	eq "and one that failed" "📦2 ⚠1" "$("$VT_SH" "$bar")"
	: >"$T/db/updates"
	eq "only the failure" "⚠1" "$("$VT_SH" "$bar")"
	rm "$HOME/.local/state/vertrice/notices/crush"
	date >"$HOME/.local/state/vertrice/updated"
	eq "a fresh heartbeat: nothing" "" "$("$VT_SH" "$bar")"
	touch -m -t 202601010000 "$HOME/.local/state/vertrice/updated"
	eq "yours over 2 days old" "⚠1" "$("$VT_SH" "$bar")"
	mkdir -p "$T/db/vertrice"; : >"$T/db/vertrice/updated"
	touch -m -t 202601010000 "$T/db/vertrice/updated"
	eq "and the system's" "⚠2" "$("$VT_SH" "$bar")"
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
