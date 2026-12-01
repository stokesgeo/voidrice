#!/bin/sh
# vertrice:summary=Update the system: errata, packages, firmware or the next snapshot (vertrice update runs it)
# vertrice:args=[--check | --boot]
# vertrice:requires-doas=true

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
# snapshot in /bsd.upgrade and not reboot. If nobody has used the machine
# for 30 minutes, it then reboots, and the boot installs the snapshot; if
# somebody has, the snapshot waits for the next night and the bar says so.
# Packages wait for the snapshot, since they are built for the newest base.
# A run that leaves nothing failed and nothing waiting writes the time to
# /var/db/vertrice/updated; a failed one writes /var/db/vertrice/failed,
# which the count shows until a run succeeds.
# Installed as /usr/local/sbin/vertrice-upgrade.

case $(sysctl -n kern.version) in *-current*|*-beta*) release= ;; *) release=1 ;; esac
stager=/usr/local/sbin/vertrice-sysupgrade
[ -x "$stager" ] || stager='sysupgrade -s -n'
db=/var/db/vertrice
mode=${1-}
failed=
mkdir -p "$db"

# idle: nobody has touched the keyboard, the mouse or a logged-in terminal
# for 30 minutes. Reading a device sets its access time, which is how w(1)
# finds a terminal's idle time; X reads the wscons keyboard and mouse.
# No X and nobody logged in is idle.
idle() {
	[ -z "$(find /dev/wskbd* /dev/wsmouse* $(who | awk '{ print "/dev/" $2 }') \
	    -amin -30 2>/dev/null)" ]
}

# After a reboot the network may not be up yet: wait up to 5 minutes for a
# default route, or leave it to tonight's run.
if [ "$mode" = --boot ]; then
	trap 'touch "$db/boot-done"' EXIT
	rm -f "$db/busy"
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
		[ -e /bsd.upgrade ] || $stager || failed="$failed sysupgrade"
		if [ -e /bsd.upgrade ]; then
			if idle; then
				rm -f "$db/busy"
				reboot
				exit
			fi
			echo "snapshot waiting: the machine was in use at $(date +%H:%M); it installs the next night it is not, or reboot" >"$db/busy"
		fi
	fi
	[ -e /bsd.upgrade ] || pkg_add -u -I || failed="$failed pkg_add"
	fw_update || failed="$failed fw_update"
	if [ -n "$failed" ]; then
		echo "update failed at $(date +%Y-%m-%dT%H:%M):$failed (root's mail says why)" >"$db/failed"
	else
		rm -f "$db/failed"
		[ -e /bsd.upgrade ] || date +%Y-%m-%dT%H:%M:%S%z >"$db/updated"
	fi
fi

rc=0
[ -z "$failed" ] || rc=1
{ cat "$db/failed" 2>/dev/null
  if [ -n "$release" ]; then syspatch -c || rc=1
  elif [ -e /bsd.upgrade ]; then
	cat "$db/busy" 2>/dev/null || echo 'snapshot staged: reboot to install it'
  fi
  [ -e /bsd.upgrade ] || pkg_add -u -I -n -v | awk '/^Adding.*->/' | sort -u
} >/var/db/updates.new && mv /var/db/updates.new /var/db/updates
exit "$rc"
