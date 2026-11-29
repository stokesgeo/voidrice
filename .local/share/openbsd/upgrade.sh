#!/bin/sh

# vertrice-upgrade: as root, install base errata (syspatch), package updates
# (pkg_add -u) and firmware (fw_update), then count what is still waiting into
# /var/db/updates, one line each, for sb-updates. --check only counts.
# -current has no errata: upgrade a snapshot with sysupgrade(8) yourself
# (on the X210AI, x210-sysupgrade keeps the patched kernel).
# Installed as /usr/local/sbin/vertrice-upgrade; vertrice-update runs it.

case $(sysctl -n kern.version) in *-current*|*-beta*) release= ;; *) release=1 ;; esac
rc=0

if [ "${1-}" != --check ]; then
	# 0: installed some (maybe syspatch itself: go again), 2: nothing left.
	while [ -n "$release" ]; do
		syspatch; s=$?
		[ "$s" -eq 0 ] || { [ "$s" -eq 2 ] || rc=1; break; }
	done
	pkg_add -u -I || rc=1
	fw_update || rc=1
fi

{ [ -z "$release" ] || syspatch -c || rc=1
  pkg_add -u -I -n -v | awk '/^Adding.*->/' | sort -u
} >/var/db/updates.new && mv /var/db/updates.new /var/db/updates
exit "$rc"
