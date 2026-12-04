# OpenBSD system work

This is OpenBSD, not Linux: no systemd, no /proc, no GNU options. Read the
installed manual (`man 8 rcctl`) rather than guessing from Linux habits.

- Services: `rcctl` (`rcctl check NAME`, `rcctl ls failed`); settings in
  /etc/rc.conf.local.
- Firewall: pf; `pfctl -nf /etc/pf.conf` checks a ruleset without loading it.
- Logs: syslogd, /var/log/messages and /var/log/daemon; daily(8) mails a summary.
- Updates: `syspatch` (base errata), `pkg_add -u` (packages), `fw_update`
  (firmware), `sysupgrade` (-current snapshots); `vertrice-upgrade` runs
  them from root's cron at 03:30 and after each reboot (`--boot`; by hand,
  `vertrice update system`), and on
  -current reboots into a new snapshot only when nobody has touched the
  keyboard, mouse or a terminal for 30 minutes. /var/db/vertrice/updated is
  the last good run, /var/db/vertrice/failed the last failed one.
- Scheduled work: cron (`crontab -l`); root's comes from Vertrice's root.cron.

Before a change that matters, write down the current state, the exact intended
effect, how you will check it and how to undo it. Check the service or device
itself afterwards, not only the command's exit status: `rcctl check`, the log,
the interface, the file read back. Hardware and account behaviour need a check
on the machine itself. Root work is for the owner (see Privilege in SKILL.md).
