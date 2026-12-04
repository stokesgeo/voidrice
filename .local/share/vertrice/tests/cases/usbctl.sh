# usbctl runs as root with no password (doas.conf), so its validation is the
# point. The mocks supply disklabel, bioctl and mount; DOAS_USER names the
# caller.

ut() { DOAS_USER=$(id -un) "$VT_SH" "$REPO/.local/share/openbsd/usbctl" "$@"; }

# mount and umount targets must stay one plain name under /mnt.
t_usbctl_targets() {
	for dir in /mnt/../etc /mnt/a/b /mnt/.. /mnt/ /etc; do
		ut mount /dev/sd1i "$dir" MSDOS 2>"$T/err" && fail "mounted on $dir"
		has "mount $dir refused" "target" "$(cat "$T/err")"
		ut umount "$dir" 2>/dev/null && fail "unmounted $dir"
	done
	notlogged 'mount'
}

t_usbctl_probe() {
	out=$(ut probe sd2) || fail "probe failed"
	eq "probe output" "sd2i 28.9G MSDOS SanDisk 3.2Gen1" "$out"
}

t_usbctl_volumes_chunk() {
	eq "attached chunk" sd0a "$(ut volumes)"
}

t_usbctl_refuses_root_and_bad_device() {
	ut mount /dev/sd1a /mnt/x MSDOS 2>"$T/err" && fail "root disk accepted"
	has "root refusal" "refusing the root disk" "$(cat "$T/err")"
	ut mount /dev/sd2 /mnt/x MSDOS 2>"$T/err" && fail "bad device accepted"
	has "device refusal" "bad device" "$(cat "$T/err")"
	notlogged 'mount'
}

t_usbctl_mounts_nosuid() {
	# usbctl creates the target; derive /mnt so the test user may.
	ctl=$(derived .local/share/openbsd/usbctl usbctl "s|/mnt|$T/mnt|g")
	DOAS_USER=$(id -un) "$VT_SH" "$ctl" mount /dev/sd2i "$T/mnt/usb" MSDOS ||
		fail "mount failed"
	u=$(id -u) g=$(id -g)
	logged "^mount_msdos -o nosuid,nodev -u $u -g $g /dev/sd2i $T/mnt/usb\$"
}

# fstab DIR, usb-handler's door for known disks: DIR is one plain name under
# /mnt with an fstab line whose spec is a DUID; nothing else is mounted.
t_usbctl_fstab() {
	u=$(derived .local/share/openbsd/usbctl usbctl "s|/etc/fstab|$VT_STATE/fstab|g")
	printf '%s\n' '#4f2a19c07d3e8b61.j /mnt/old msdos rw 0 0' \
		'4f2a19c07d3e8b61.i /mnt/usb msdos rw,nodev,nosuid 0 0' \
		'/dev/sd2i /mnt/path msdos rw,nodev,nosuid 0 0' \
		'4f2a19c07d3e8b61 /mnt/nopart msdos rw 0 0' \
		'4f2a19c07d3e8b61.i /mnt/../x msdos rw 0 0' >"$VT_STATE/fstab"
	for dir in /mnt/../x /mnt/path /mnt/nopart /mnt/none /mnt/old /mnt/a/b /etc; do
		DOAS_USER=$(id -un) "$VT_SH" "$u" fstab "$dir" 2>"$T/err" && fail "mounted $dir"
		has "$dir refused" "usbctl:" "$(cat "$T/err")"
	done
	notlogged '^mount '
	DOAS_USER=$(id -un) "$VT_SH" "$u" fstab /mnt/usb || fail "known disk refused"
	logged '^mount /mnt/usb$'
}
