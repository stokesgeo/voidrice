#!/bin/sh
# vertrice:summary=Update the system: errata, packages, firmware or the next snapshot (vertrice update runs it)
# vertrice:args=[--check | --boot]
# vertrice:requires-doas=true
# vertrice:hidden=true

# vertrice-upgrade: as root, bring the system up to date, then count what is
# still waiting into /var/db/updates, one line each, for sb-updates.
#	vertrice-upgrade		update; root's cron runs it at 03:30
#	vertrice-upgrade --check	only count
#	vertrice-upgrade --boot		after a reboot (root's cron, @reboot):
#					packages and firmware, once the network is up;
#					it then touches /var/db/vertrice/boot-done,
#					which the owner's boot update waits for
# A release gets errata (syspatch), packages (pkg_add -u) and firmware.
# -current gets the newest snapshot staged with sysupgrade -s -n, or with
# /usr/local/sbin/vertrice-sysupgrade if the machine has its own way (the
# X210AI: x210-sysupgrade, for its patched kernel). Either must leave the
# snapshot in /bsd.upgrade and not reboot. Without vertrice-sysupgrade, a
# kernel the project did not build gets no snapshot, and the bar says so.
# If nobody has used the machine for 30 minutes, it then reboots, and the
# boot installs the snapshot; if somebody has, the snapshot waits for the
# next night and the bar says so. A root filesystem on a softraid CRYPTO
# volume never reboots by itself: its boot asks for the passphrase, so the
# snapshot waits and the bar says to reboot to install it.
# The boot loader boots /bsd.upgrade whenever it is there and executable, and
# the installer removes it as it starts the upgrade, so one still there at
# --boot did not install (the loader's own guard, taking x off it, fails on
# a CRYPTO volume, which it cannot write). It is removed, the bar says so, and
# no snapshot is staged again until vertrice update system is run by hand (in
# a terminal), or a machine whose installer hangs would hang every night.
# A future goal is unattended nights on a CRYPTO root, unlocking without
# typing. softraid unlocks unattended only from a keydisk, a partition on a
# USB storage device; a YubiKey is not one and would need its own design.
# Packages wait for the snapshot, since they are built for the newest base.
# A run that leaves nothing failed and nothing waiting writes the time to
# /var/db/vertrice/updated; a failed one writes /var/db/vertrice/failed,
# which the count shows until a run succeeds.
# Installed as /usr/local/sbin/vertrice-upgrade, the name root's cron
# runs; by hand it is vertrice update system (vertrice-update-system).

kernel=$(sysctl -n kern.version)
case $kernel in *-current*|*-beta*) release= ;; *) release=1 ;; esac
stager=/usr/local/sbin/vertrice-sysupgrade
# The stock bsd.rd hangs a machine whose kernel needs local patches: without
# the machine's own stager, stage only under a kernel the project built.
if [ ! -x "$stager" ]; then
	case $kernel in *@*.openbsd.org:*) stager='sysupgrade -s -n' ;; *) stager= ;; esac
fi
db=/var/db/vertrice
mode=${1-}
failed=
mkdir -p "$db"

staged() { [ -e /bsd.upgrade ]; }

# crypto: the root filesystem is on a softraid CRYPTO volume. bioctl prints
# a volume as "softraid0 0 Online SIZE sd1 CRYPTO".
crypto() {
	root=$(mount | awk '$3 == "/" { sub("^/dev/", "", $1); sub("[a-p]$", "", $1); print $1 }')
	bioctl softraid0 2>/dev/null |
		awk -v d="$root" '$5 == d && $6 == "CRYPTO" { f = 1 } END { exit !f }'
}

# idle: nobody has touched the keyboard, the mouse or a logged-in terminal
# for 30 minutes. Reading a device sets its access time, which is how w(1)
# finds a terminal's idle time; X reads the wscons keyboard and mouse.
# No X and nobody logged in is idle.
idle() {
	[ -z "$(find /dev/wskbd* /dev/wsmouse* $(who | awk '{ print "/dev/" $2 }') \
	    -amin -30 2>/dev/null)" ]
}

# After a reboot a snapshot still staged did not install. The network may
# not be up yet: wait up to 5 minutes for a default route, or leave it to
# tonight's run.
if [ "$mode" = --boot ]; then
	trap 'touch "$db/boot-done"' EXIT
	rm -f "$db/busy"
	if staged; then
		rm -f /bsd.upgrade
		echo "update failed at $(date +%Y-%m-%dT%H:%M): the staged snapshot did not install; run vertrice update system to try again" >"$db/hold"
	fi
	i=0
	until route -n get default >/dev/null 2>&1; do
		i=$((i + 1))
		[ "$i" -le 60 ] || exit 0
		sleep 5
	done
fi

if [ "$mode" != --check ]; then
	if [ -n "$release" ]; then
		# 0: installed some (maybe syspatch itself: go again), 2: none left.
		while :; do
			syspatch; s=$?
			[ "$s" -eq 0 ] || { [ "$s" -eq 2 ] || failed="$failed syspatch"; break; }
		done
	elif [ "$mode" != --boot ]; then
		[ ! -t 0 ] || rm -f "$db/hold"
		if [ -n "$stager" ] && [ ! -e "$db/hold" ]; then
			staged || $stager || failed="$failed sysupgrade"
			if staged && ! crypto; then
				if idle; then
					rm -f "$db/busy"
					reboot
					exit
				fi
				echo "snapshot waiting: the machine was in use at $(date +%H:%M); it installs the next night it is not, or reboot" >"$db/busy"
			fi
		fi
	fi
	staged || pkg_add -u -I || failed="$failed pkg_add"
	fw_update || failed="$failed fw_update"
	if [ -n "$failed" ]; then
		echo "update failed at $(date +%Y-%m-%dT%H:%M):$failed (root's mail says why)" >"$db/failed"
	else
		rm -f "$db/failed"
		staged || date +%Y-%m-%dT%H:%M:%S%z >"$db/updated"
	fi
fi

rc=0
[ -z "$failed" ] || rc=1
{ cat "$db/failed" "$db/hold" 2>/dev/null
  if [ -n "$release" ]; then syspatch -c || rc=1
  elif staged; then
	cat "$db/busy" 2>/dev/null || echo 'snapshot staged: reboot to install it'
  elif [ -z "$stager" ]; then
	echo 'update failed: snapshot not staged: locally built kernel and no vertrice-sysupgrade'
  fi
  staged || pkg_add -u -I -n -v | awk '/^Adding.*->/' | sort -u
} >/var/db/updates.new && mv /var/db/updates.new /var/db/updates
exit "$rc"
