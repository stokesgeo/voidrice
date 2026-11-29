# usbctl runs as root with no password (doas.conf): its mount and umount
# targets must stay one plain name under /mnt.

t_usbctl_targets() {
	u=$REPO/.local/share/openbsd/usbctl
	for dir in /mnt/../etc /mnt/a/b /mnt/.. /mnt/ /etc; do
		DOAS_USER=$(id -un) "$VT_SH" "$u" mount /dev/sd1i "$dir" MSDOS 2>"$T/err" &&
			fail "mounted on $dir"
		has "mount $dir refused" "target" "$(cat "$T/err")"
		DOAS_USER=$(id -un) "$VT_SH" "$u" umount "$dir" 2>/dev/null && fail "unmounted $dir"
	done
	notlogged 'mount'
}
