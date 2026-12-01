#!/bin/sh
# vertrice:summary=Update the system: errata, packages, firmware or the next snapshot (vertrice update runs it)
# vertrice:args=[--check]
# vertrice:requires-doas=true

# vertrice-upgrade: as root, bring the system up to date, then count what is
# still waiting into /var/db/updates, one line each, for sb-updates.
#	vertrice-upgrade		update; vertrice-update runs it
#	vertrice-upgrade --check	only count
# A release gets errata (syspatch), packages (pkg_add -u) and firmware.
# -current gets the newest snapshot staged with sysupgrade -s -n, or with
# /usr/local/sbin/vertrice-sysupgrade if the machine has its own way (the
# X210AI: x210-sysupgrade, for its patched kernel). A staged snapshot is
# installed at the next reboot; packages wait for it, since they are built
# for the newest base.
# Installed as /usr/local/sbin/vertrice-upgrade.

case $(sysctl -n kern.version) in *-current*|*-beta*) release= ;; *) release=1 ;; esac
stager=/usr/local/sbin/vertrice-sysupgrade
[ -x "$stager" ] || stager='sysupgrade -s -n'
rc=0

if [ "${1-}" != --check ]; then
	if [ -n "$release" ]; then
		# 0: installed some (maybe syspatch itself: go again), 2: none left.
		while :; do
			syspatch; s=$?
			[ "$s" -eq 0 ] || { [ "$s" -eq 2 ] || rc=1; break; }
		done
	elif [ ! -e /bsd.upgrade ]; then
		$stager || rc=1
	fi
	[ -e /bsd.upgrade ] || pkg_add -u -I || rc=1
	fw_update || rc=1
fi

{ if [ -n "$release" ]; then syspatch -c || rc=1
  elif [ -e /bsd.upgrade ]; then echo 'snapshot staged: reboot to install it'
  fi
  [ -e /bsd.upgrade ] || pkg_add -u -I -n -v | awk '/^Adding.*->/' | sort -u
} >/var/db/updates.new && mv /var/db/updates.new /var/db/updates
exit "$rc"
