# vertrice-install: the system half, run as root on the machine. Here a copy
# of the installer sits beside a copy of its data, with /etc and /root
# rewritten to $R (see derived in lib.sh).
# pkg_add, pfctl, doas and crontab are mocks; rcctl and newaliases log;
# stat names the checkout's owner, "puffy".

inst_setup() {
	R=$T/sys
	mkdir -p "$T/x/bin" "$T/x/share" "$R/etc/hotplug" "$R/etc/login.conf.d" "$R/root" "$R/var/db" "$R/usr/local/sbin" "$R/usr/local/bin"
	cp -R "$REPO/.local/share/openbsd" "$T/x/share/"
	derived .local/bin/vertrice-install x/bin/vertrice-install \
		"s|/etc/|$R/etc/|g; s|/root/|$R/root/|g; s|/var/db/hotplug-disk|$R/var/db/hotplug-disk|g; s|/var/db/vertrice|$R/var/db/vertrice|g; s|/usr/local/bin/|$R/usr/local/bin/|g; s|upgrade.sh /usr/local/sbin/vertrice-upgrade|upgrade.sh $R/usr/local/sbin/vertrice-upgrade|; s|node-install /usr/local/sbin/|node-install $R/usr/local/sbin/|; s|/usr/local/vertrice-build|$R/usr/local/vertrice-build|" >/dev/null
	# Verify the future root:wheel argv without changing fixture ownership.
	cat >"$T/bin/install" <<'EOF'
#!/bin/sh
printf 'install %s\n' "$*" >>"$VT_STATE/log"
if [ "$1" = -d ]; then
	shift
	if [ "$1" = -o ]; then shift 4; fi
	exec /usr/bin/install -d "$@"
fi
if [ "$1" = -o ]; then shift 4; fi
exec /usr/bin/install "$@"
EOF
	chmod +x "$T/bin/install"
	for m in rcctl stat newaliases; do ln -s "$VT_MOCKS/_log" "$T/bin/$m"; done
	printf '#!/bin/sh\necho user\n' >"$T/bin/id"; chmod +x "$T/bin/id"
	echo puffy >"$VT_STATE/out.stat"	# stat -f %Su: the checkout's owner
	printf '0\t*\t*\t*\t*\t/usr/bin/newsyslog\n' >"$VT_STATE/crontab.user"
	printf '0\t9\t*\t*\t1\tlogger monday\n' >"$VT_STATE/crontab.puffy"
	mkdir -p "$R/etc/mail"
	printf 'daemon:\troot\n# Well-known aliases -- these should be filled in!\n# root:\n' >"$R/etc/mail/aliases"
	printf '/dev/ttyC0\t0600\t/dev/console\n' >"$R/etc/fbtab"
	data=$T/x/share/openbsd
}
inst_run() { "$VT_SH" "$T/x/bin/vertrice-install" >"$T/out" 2>&1; }
inst() { printf 'yes\n' | inst_run; }
inst_fragments() { cat "$data/root.cron"; }

t_install_consent() {
	inst_setup
	inst || fail "explicit consent rejected: $(cat "$T/out")"
	has "overwrite warning" 'overwrites system configuration and firewall rules' "$(cat "$T/out")"
	has "reset warning" 'resets service settings and power tuning' "$(cat "$T/out")"
	has "explicit prompt" 'Type yes to continue:' "$(cat "$T/out")"
	logged '^pkg_add -l pkglist$'
}

inst_cancelled() {
	has "clean cancellation" 'cancelled; no changes made' "$(cat "$T/out")"
	[ ! -s "$VT_STATE/log" ] || fail "commands ran before consent: $(cat "$VT_STATE/log")"
	diff -r "$T/sys.before" "$R" || fail "system files changed without consent"
	cmp -s "$T/cron.before" "$VT_STATE/crontab.user" || fail "crontab changed without consent"
}

inst_cancel_setup() {
	inst_setup
	# A refusal must not even run the exit trap's cleanup.
	echo 'existing staging file' >"$R/etc/doas.new"
	cp -R "$R" "$T/sys.before"
	cp "$VT_STATE/crontab.user" "$T/cron.before"
}

t_install_decline() {
	inst_cancel_setup
	for reply in no '' y YES 'yes please'; do
		printf '%s\n' "$reply" | inst_run && fail "accepted refusal: $reply"
		inst_cancelled
	done
}

t_install_eof() {
	inst_cancel_setup
	inst_run </dev/null && fail "accepted EOF"
	inst_cancelled
	printf yes | inst_run && fail "accepted incomplete input at EOF"
	inst_cancelled
}

# -y, for a script (the bootstrap): no question, even with stdin closed,
# and none from pkg_add (-I). Asked, the install leaves pkg_add's questions
# to whoever answered (the other cases log pkg_add -l pkglist, no -I).
t_install_yes() {
	inst_setup
	"$VT_SH" "$T/x/bin/vertrice-install" -y <&- >"$T/out" 2>&1 || fail "-y did not install: $(cat "$T/out")"
	hasnt "no question" 'Type yes' "$(cat "$T/out")"
	logged '^pkg_add -I -l pkglist$'
}

# The owner check: root, or a name that is not a login, stops the install
# before anything runs.
t_install_owner_refused() {
	inst_setup
	for owner in root '' '-x' 'a b'; do
		printf '%s\n' "$owner" >"$VT_STATE/out.stat"
		: >"$VT_STATE/log"
		inst && fail "owner [$owner] accepted"
		has "says why" 'script owner must be a nonroot Unix login name' "$(cat "$T/out")"
		notlogged '^(pkg_add|doas|pfctl|crontab|rcctl)'
	done
}

# Each service enabled outside base comes from a package in pkglist, or
# rcctl fails on the machine (here it is a mock). provides SERVICE:PACKAGE.
t_install_services_packaged() {
	inst_setup; inst || fail "install failed: $(cat "$T/out")"
	base=' apmd hotplugd unwind '
	provides=' messagebus:dbus obsdfreqd:obsdfreqd '
	services=$(sed -n 's/^rcctl enable //p' "$VT_STATE/log")
	[ -n "$services" ] || fail 'no service enabled'
	for s in $services; do
		case $base in *" $s "*) continue ;; esac
		case $provides in *" $s:"*) ;; *) fail "service $s: no package named here" ;; esac
		p=${provides#*" $s:"}; p=${p%% *}
		grep -Fxq "$p" "$data/pkglist" || fail "service $s: its package $p is not in pkglist"
	done
}

# The incident of 2026-12-15: pkglist named neomutt after it grew flavours,
# and python3 after it became python%3; the first boot stopped. pkg_add -n
# -I resolves every name against the machine's mirror without installing,
# and an ambiguous or missing one is an error. OpenBSD and online only.
t_install_pkglist_resolves() {
	[ "$VT_HOST" = OpenBSD ] || skip 'pkg_add is OpenBSD'
	PATH=/usr/sbin:/usr/bin:/sbin:/bin	# the real route, pkg_info and pkg_add
	route -n get default >/dev/null 2>&1 || skip 'offline: no default route'
	[ -n "$(pkg_info -Q quirks 2>/dev/null)" ] || skip 'the package mirror is unreachable'
	bad=
	for list in pkglist pkglist.extra; do
		out=$(pkg_add -n -I -l "$REPO/.local/share/openbsd/$list" 2>&1); rc=$?
		names=$(printf '%s\n' "$out" | grep -E "^(Ambiguous|Can't find)")
		[ -z "$names" ] || bad="$bad
$list: $names"
		# A dry run installs nothing, so a package whose @tag is defined by a
		# dependency (texlive_mktexlsr's mktexlsr) fails with "@tag NAME
		# definition not found" and drags its dependants with it; a real
		# install defines the tag first. That failure says nothing of names.
		printf '%s\n' "$out" | grep -q '^Error in .*: @tag .* definition not found$' && rc=0
		[ "$rc" -eq 0 ] || [ -n "$names" ] || bad="$bad
$list: pkg_add -n exited $rc: $(printf '%s\n' "$out" | tail -n 5)"
	done
	eq "names pkg_add cannot resolve" "" "${bad#?}"
}

t_install_system() {
	inst_setup; inst
	logged '^pkg_add -l pkglist$'
	cmp -s "$data/doas.conf" "$R/etc/doas.conf" || fail "doas.conf not installed"
	logged "^doas -C $R/etc/doas.new\$"
	[ -e "$R/etc/doas.new" ] && fail "doas.new left"
	cmp -s "$data/root.kshrc" "$R/root/.kshrc" || fail "no /root/.kshrc"
	cmp -s "$data/login.conf.d/staff" "$R/etc/login.conf.d/staff" || fail "no staff class"
	logged '^pfctl -nf pf.conf$'
	logged "^pfctl -f $R/etc/pf.conf\$"
	cmp -s "$data/pf.conf" "$R/etc/pf.conf" || fail "pf.conf not installed"
	cmp -s "$data/apm-suspend" "$R/etc/apm/suspend" || fail "no /etc/apm/suspend"
	eq "hibernate" suspend "$(readlink "$R/etc/apm/hibernate")"
	cmp -s "$data/hotplug-attach" "$R/etc/hotplug/attach" || fail "no /etc/hotplug/attach"
	cmp -s "$data/hotplug-detach" "$R/etc/hotplug/detach" || fail "no /etc/hotplug/detach"
	cmp -s "$data/usbctl" "$R/usr/local/bin/usbctl" || fail "no usbctl"
	[ -f "$R/var/db/hotplug-disk" ] && [ ! -s "$R/var/db/hotplug-disk" ] ||
		fail "no empty /var/db/hotplug-disk for hotplug-watch"
	cmp -s "$data/upgrade.sh" "$R/usr/local/sbin/vertrice-upgrade" || fail "updater not installed"
	[ -n "$(find "$R/usr/local/sbin/vertrice-upgrade" -perm 0755)" ] || fail "updater mode is not 0755"
	logged "^install -o root -g wheel -m 755 upgrade.sh $R/usr/local/sbin/vertrice-upgrade\$"
	cmp -s "$data/node-install" "$R/usr/local/sbin/vertrice-node-install" || fail "no vertrice-node-install"
	# The one password-free rule for it, exactly: that script, wheel, nothing more.
	eq "node-install doas rule" 'permit nopass :wheel cmd /usr/local/sbin/vertrice-node-install' \
		"$(grep vertrice-node-install "$R/etc/doas.conf" | grep -v '^#')"
	logged "^install -o root -g wheel -m 755 node-install $R/usr/local/sbin/vertrice-node-install\$"
	logged "^install -d -o puffy -m 700 $R/usr/local/vertrice-build\$"
	eq "root's crontab: kept, plus the updater jobs" "$(printf '0\t*\t*\t*\t*\t/usr/bin/newsyslog\n'; inst_fragments)" \
		"$(cat "$VT_STATE/crontab.user")"
	grep -Eq '^30	3	\*	\*	\*	-ns /usr/local/sbin/vertrice-upgrade # vertrice$' "$VT_STATE/crontab.user" ||
		fail "no nightly system update at 03:30"
	grep -Eq '^@reboot	-ns /usr/local/sbin/vertrice-upgrade --boot # vertrice$' "$VT_STATE/crontab.user" ||
		fail "no system update after a reboot"
	grep -Eq '^@reboot	-ns \$HOME/.local/bin/openbsd/vertrice-update --user --boot # vertrice$' "$VT_STATE/crontab.puffy" ||
		fail "no user update after a reboot"
	grep -Fq '*/15	*	*	*	*	-ns [ -s $HOME/.config/mbsync/config ] && PATH=$PATH:/usr/local/bin MBSYNCRC=$HOME/.config/mbsync/config $HOME/.local/bin/openbsd/vertrice-mail-sync # vertrice' \
	    "$VT_STATE/crontab.puffy" || fail "no mail download every 15 minutes"
	logged '^rcctl enable apmd hotplugd unwind$'
	logged '^rcctl enable messagebus obsdfreqd$'
	logged '^rcctl set apmd flags -L -z 17$'
	logged '^rcctl set obsdfreqd flags -m 100,75 -r 20,90 -T 85,60$'
	cmp -s "$data/wsconsctl.conf" "$R/etc/wsconsctl.conf" || fail "wsconsctl.conf"
	cmp -s "$data/sysctl.conf" "$R/etc/sysctl.conf" || fail "sysctl.conf"
	eq "fbtab: kept, plus the camera" "$(printf '/dev/ttyC0\t0600\t/dev/console\n'; cat "$data/fbtab")" "$(cat "$R/etc/fbtab")"
	logged "^stat -f %Su $T/x/bin/vertrice-install\$"
	eq "the owner's crontab: kept, plus the nightly vertrice-update" \
		"$(printf '0\t9\t*\t*\t1\tlogger monday\n'; cat "$data/user.cron")" "$(cat "$VT_STATE/crontab.puffy")"
	eq "root's mail to the owner" "root: puffy" "$(grep '^root:' "$R/etc/mail/aliases")"
	logged '^newaliases $'
}

t_install_mail_kept() {
	# A root alias already set is left alone.
	inst_setup
	echo 'root: someone@example.org' >>"$R/etc/mail/aliases"
	inst
	eq "root alias kept" 'root: someone@example.org' "$(grep '^root:' "$R/etc/mail/aliases")"
	logged '^newaliases $'
}

t_install_twice() {
	# A second run leaves doas.conf as it was and adds the cron lines once.
	inst_setup; inst; inst
	cmp -s "$data/doas.conf" "$R/etc/doas.conf" || fail "doas.conf changed: $(cat "$R/etc/doas.conf")"
	eq "root's table once" "$(printf '0\t*\t*\t*\t*\t/usr/bin/newsyslog\n'; inst_fragments)" "$(cat "$VT_STATE/crontab.user")"
	eq "one user job" 1 "$(grep -c 'vertrice-update --user --boot # vertrice$' "$VT_STATE/crontab.puffy")"
	eq "one mail job" 1 "$(grep -c 'vertrice-mail-sync # vertrice$' "$VT_STATE/crontab.puffy")"
	eq "the owner's own job kept" 1 "$(grep -c 'logger monday' "$VT_STATE/crontab.puffy")"
	eq "one root alias" 1 "$(grep -c '^root:' "$R/etc/mail/aliases")"
	echo sd1 >"$R/var/db/hotplug-disk"; inst
	eq "the last disk's name kept" sd1 "$(cat "$R/var/db/hotplug-disk")"
}

# The install records checksums of its sources; status and the bar flag a
# checkout that has moved past them until the next install.
t_install_drift() {
	inst_setup; inst
	[ -n "$(find "$R/var/db/vertrice/installed" -perm 0644)" ] || fail "record is not 0644"
	mkdir -p "$HOME/.local/share"
	ln -s "$data" "$HOME/.local/share/openbsd"
	sed="s|/var/db/vertrice|$R/var/db/vertrice|g;s|/var/db/updates|$R/var/db/updates|g"
	st=$(derived .local/bin/openbsd/vertrice-status vertrice-status "$sed")
	bar=$(derived .local/bin/statusbar/sb-updates sb-updates "$sed")
	hasnt "same: no notice" 'system files changed' "$("$VT_SH" "$st")"
	eq "same: nothing on the bar" "" "$("$VT_SH" "$bar")"
	echo '# changed' >>"$data/upgrade.sh"
	has "changed: a notice" 'install: system files changed: run vertrice install' "$("$VT_SH" "$st")"
	eq "changed: the bar warns" "⚠1" "$("$VT_SH" "$bar")"
	inst
	hasnt "reinstalled: no notice" 'system files changed' "$("$VT_SH" "$st")"
	eq "reinstalled: nothing on the bar" "" "$("$VT_SH" "$bar")"
}

t_install_doas_rejected() {
	inst_setup
	echo 'permit persist :wheel' >"$R/etc/doas.conf"
	echo 1 >"$VT_STATE/rc.doas"
	inst
	eq "doas.conf unchanged" 'permit persist :wheel' "$(cat "$R/etc/doas.conf")"
}

# Failure injection is local to this fixture, not the shared command mocks.
inst_cron_mock() {
	cat >"$T/bin/crontab" <<'EOF'
#!/bin/sh
if [ "$1" = -l ] && [ -e "$VT_STATE/cron.read.rc" ]; then
	echo 'crontab -l' >>"$VT_STATE/log"
	cat "$VT_STATE/cron.read.out" 2>/dev/null
	cat "$VT_STATE/cron.read.err" >&2
	exit "$(cat "$VT_STATE/cron.read.rc")"
fi
if [ "$1" != -l ] && [ -e "$VT_STATE/cron.write.fail" ]; then
	echo 'crontab write rejected' >>"$VT_STATE/log"
	exit 1
fi
exec "$VT_MOCKS/crontab" "$@"
EOF
	chmod +x "$T/bin/crontab"
}

t_install_cron_absent() {
	inst_setup
	rm "$VT_STATE/crontab.user" "$VT_STATE/crontab.puffy"
	inst || fail "absent tables rejected: $(cat "$T/out")"
	eq "root: ours only" "$(inst_fragments)" "$(cat "$VT_STATE/crontab.user")"
	eq "user: ours only" "$(cat "$data/user.cron")" "$(cat "$VT_STATE/crontab.puffy")"
}

# Older installs tagged their lines "# vertrice-update-count" and
# "# vertrice-overnight-upgrade", and the first ones wrote the check and
# freshclam lines untagged: all replaced; other untagged lines stay.
t_install_cron_replaces_old_lines() {
	inst_setup
	cat >>"$VT_STATE/crontab.user" <<'EOF2'
MAILTO=operator
30 3 * * * /usr/local/sbin/vertrice-upgrade --custom
# vertrice-update-count (root per-user table)
~	*/4	*	*	*	-ns /usr/local/sbin/vertrice-upgrade --check
~	2	*	*	*	-s /usr/local/bin/freshclam --config-file=/etc/freshclam.conf --foreground
~	*/4	*	*	*	-ns /usr/local/sbin/vertrice-upgrade --check # vertrice-update-count
30	3	*	*	*	-s /usr/local/sbin/vertrice-upgrade --nightly puffy # vertrice-overnight-upgrade
0 6 * * * logger preserve-me
EOF2
	inst || fail "install failed"
	expect=$(printf '0\t*\t*\t*\t*\t/usr/bin/newsyslog\nMAILTO=operator\n30 3 * * * /usr/local/sbin/vertrice-upgrade --custom\n0 6 * * * logger preserve-me\n'; inst_fragments)
	eq "old lines replaced, others kept" "$expect" "$(cat "$VT_STATE/crontab.user")"
	inst || fail "repeat failed"
	eq "repeat unchanged" "$expect" "$(cat "$VT_STATE/crontab.user")"
}

# A table that cannot be read is never replaced: root's holds daily(8).
t_install_cron_read_failure() {
	inst_setup; inst_cron_mock
	cp "$VT_STATE/crontab.user" "$T/cron.original"
	printf 'crontab: /var/cron/tabs/root: Permission denied\n' >"$VT_STATE/cron.read.err"
	echo 1 >"$VT_STATE/cron.read.rc"
	inst && fail "read failure accepted"
	cmp -s "$T/cron.original" "$VT_STATE/crontab.user" || fail "table replaced"
	has "says why" 'Permission denied' "$(cat "$T/out")"
	notlogged '^rcctl'
}

t_install_cron_install_failure() {
	inst_setup; inst_cron_mock
	cp "$VT_STATE/crontab.user" "$T/cron.original"
	: >"$VT_STATE/cron.write.fail"
	inst && fail "crontab install failure accepted"
	cmp -s "$T/cron.original" "$VT_STATE/crontab.user" || fail "table replaced despite rejection"
	notlogged '^rcctl'
}

t_install_pf_rejected() {
	inst_setup
	printf 'pass\n' >"$R/etc/pf.conf"
	echo 1 >"$VT_STATE/rc.pfctl"
	inst
	eq "pf.conf unchanged" pass "$(cat "$R/etc/pf.conf")"
	notlogged '^pfctl -f'
}

t_install_package_failure_stops() {
	inst_setup
	echo 1 >"$VT_STATE/rc.pkg_add"
	if inst; then fail "package failure reported success"; fi
	notlogged '^doas -C'
	[ ! -e "$R/etc/pf.conf" ] || fail "configuration changed after package failure"
}

t_install_doas_failure_stops() {
	inst_setup
	echo 1 >"$VT_STATE/rc.doas"
	if inst; then fail "doas validation failure reported success"; fi
	notlogged '^pfctl'
}

t_install_pf_failure_stops() {
	inst_setup
	echo 1 >"$VT_STATE/rc.pfctl"
	if inst; then fail "pf validation failure reported success"; fi
	notlogged '^rcctl'
}

t_install_appends_once() {
	inst_setup; inst
	cp "$R/etc/wsconsctl.conf" "$T/wsconsctl.first"
	cp "$R/etc/fbtab" "$T/fbtab.first"
	cp "$R/etc/sysctl.conf" "$T/sysctl.first"
	inst
	cmp -s "$T/wsconsctl.first" "$R/etc/wsconsctl.conf" || fail "wsconsctl.conf duplicated on rerun"
	cmp -s "$T/fbtab.first" "$R/etc/fbtab" || fail "fbtab duplicated on rerun"
	cmp -s "$T/sysctl.first" "$R/etc/sysctl.conf" || fail "sysctl.conf duplicated on rerun"
}

t_install_staff_class() {
	# One record: staff:\ first, :tc=default: last, every line between a
	# :cap:\ continuation; base staff's own caps kept (login.conf.d replaces
	# the whole record, login.conf(5)).
	f=$REPO/.local/share/openbsd/login.conf.d/staff
	rec=$(grep -v '^#' "$f")
	eq "first" 'staff:\' "$(printf '%s\n' "$rec" | sed -n 1p)"
	eq "last" '	:tc=default:' "$(printf '%s\n' "$rec" | sed -n '$p')"
	eq "continuations" "" "$(printf '%s\n' "$rec" | sed '1d;$d' | grep -v '^	:[^:]*:\\$')"
	for c in datasize-cur=4096M openfiles-cur=4096 maxproc-max=512 ignorenologin requirehome@; do
		grep -q ":$c:" "$f" || fail "no $c"
	done
}

t_install_pf_sample() {
	# The active rules, comments stripped: nothing opens inbound but IPv6
	# neighbour discovery, and OpenBSD's _pbuild block stays.
	eq "active rules" "set skip on lo
block in
pass out
pass in inet6 proto icmp6 icmp6-type { neighbrsol neighbradv routeradv }
block return out log proto {tcp udp} user _pbuild" \
		"$(sed 's/[[:space:]]*#.*//' "$REPO/.local/share/openbsd/pf.conf" | grep .)"
}

# /etc/apm/suspend: a fake xidle in $T records the signal it gets. SIGUSR1
# is what makes the real one start xlock; anything else would kill it.
t_apm_suspend_locks() {
	command -v cc >/dev/null 2>&1 || skip "no C compiler for the named xidle fixture"
	# A real executable has the process name that pkill -x matches.
	cat >"$T/xidle.c" <<'EOF'
#include <signal.h>
#include <stdio.h>
#include <unistd.h>

static volatile sig_atomic_t received;
static void caught(int sig) { received = sig; }
int main(void) {
    FILE *f;
    sigset_t blocked, previous;
    sigemptyset(&blocked);
    sigaddset(&blocked, SIGUSR1);
    sigaddset(&blocked, SIGTERM);
    sigprocmask(SIG_BLOCK, &blocked, &previous);
    signal(SIGUSR1, caught);
    signal(SIGTERM, caught);
    f = fopen("xidle.ready", "w");
    if (!f) return 1;
    fclose(f);
    while (!received) sigsuspend(&previous);
    f = fopen("xidle.got", "w");
    if (!f) return 1;
    fputs(received == SIGUSR1 ? "USR1\n" : "TERM\n", f);
    return fclose(f) != 0;
}
EOF
	cc -o "$T/xidle" "$T/xidle.c" || fail "cannot build xidle fixture"
	"$T/xidle" &
	track $!
	waitfor 2 test -e "$T/xidle.ready" || fail "fake xidle never installed its handlers"
	VT_SLEEP=0 sh "$REPO/.local/share/openbsd/apm-suspend"
	logged '^pkill -USR1 -x xidle$'
	waitfor 2 test -e "$T/xidle.got" || fail "xidle got no signal"
	eq "signal xidle got" USR1 "$(cat "$T/xidle.got")"
}

t_apm_suspend_no_x() {
	# No X session: nothing to lock. apmd ignores the exit status
	# (apmd.c, do_etc_file), so suspend goes ahead either way.
	sh "$REPO/.local/share/openbsd/apm-suspend"
	logged '^pkill -USR1 -x xidle$'
}

t_install_cron_mail_reads_the_setup_config() {
	# The cron download, as cron runs it (env -i, PATH=/usr/bin:/bin), reads
	# the configuration setup uses when the profile is not loaded. Both go
	# through mw's one mbsyncrc: setup writes it, mw -Y syncs it.
	[ -x /bin/sha256 ] || skip 'mw checks its mailsync with OpenBSD sha256'
	h=$T/cronhome bin=$T/cronhome/.local/bin/openbsd
	mkdir -p "$bin" "$h/.local/share/openbsd/mail/mutt-wizard" "$h/.config/mbsync"
	cp "$REPO/.local/bin/openbsd/vertrice-mail" "$REPO/.local/bin/openbsd/vertrice-mail-sync" "$bin/"
	cp -R "$REPO/.local/share/openbsd/mail/mutt-wizard/runtime" "$h/.local/share/openbsd/mail/mutt-wizard/"
	# The launchers put their own directory first: this mbsync is found there.
	printf '#!/bin/sh\nprintf "%%s\\n" "$*" >>"$HOME/mbsync-calls"\n' >"$bin/mbsync"
	chmod +x "$bin/mbsync"
	printf 'Channel fixture\n' >"$h/.config/mbsync/config"
	env -i HOME="$h" PATH="$bin:/usr/bin:/bin" "$bin/vertrice-mail" -Y >"$T/out" 2>&1 ||
		fail "setup's sync failed: $(cat "$T/out")"
	job=$(sed -n 's/^\*\/15	\*	\*	\*	\*	-ns \(.*vertrice-mail-sync\) # vertrice$/\1/p' "$REPO/.local/share/openbsd/user.cron")
	[ -n "$job" ] || fail 'no mail line in user.cron'
	env -i HOME="$h" PATH=/usr/bin:/bin /bin/sh -c "$job" >"$T/out" 2>&1 ||
		fail "cron's sync failed: $(cat "$T/out")"
	eq 'setup and cron sync one file' "-c $h/.config/mbsync/config fixture
-c $h/.config/mbsync/config fixture" "$(cat "$h/mbsync-calls")"
}
