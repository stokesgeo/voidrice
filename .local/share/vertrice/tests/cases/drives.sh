# mounter and unmounter. Every privileged step is `doas /usr/local/bin/usbctl`
# (tested itself in usbctl.sh), so they ask for no password. Here that call
# runs a stub that logs "usbctl ARGS" and passes the read-only verbs (probe,
# volumes, unlock) to the real usbctl over the mocks. The mock machine (see
# mock/disklabel): sd0 is the internal SSD, a softraid chunk in use; sd1 is
# the encrypted system volume on it; sd2 is a USB stick with one FAT
# partition; cd0 is empty. Both pickers need a terminal on stdin (else they
# reopen themselves in one), so they run under with_tty.

stick="💾 sd2i 28.9G MSDOS SanDisk 3.2Gen1"
crypt="🔒 sd2a 28.9G CRYPTO SanDisk 3.2Gen1"

stub_usbctl() {
	cat >"$T/usbctl" <<EOF
#!/bin/sh
echo "usbctl \$*" >>"\$VT_STATE/log"
case \$1 in probe|volumes|unlock)
	DOAS_USER=\$(id -un) exec "\$VT_SH" "$REPO/.local/share/openbsd/usbctl" "\$@" ;;
esac
exit "\$(cat "\$VT_STATE/rc.usbctl" 2>/dev/null || echo 0)"
EOF
	chmod +x "$T/usbctl"
	mounter=$(derived .local/bin/mounter mounter \
		"s|doas /usr/local/bin/usbctl|$T/usbctl|g; s|/etc/fstab|$VT_STATE/fstab|g")
	unmounter=$(derived .local/bin/unmounter unmounter "s|doas /usr/local/bin/usbctl|$T/usbctl|g")
}

# add_partition DISK LINE: the default label of DISK plus one partition.
add_partition() {
	disklabel "$1" >"$VT_STATE/disklabel.$1.new"
	printf '%s\n' "$2" >>"$VT_STATE/disklabel.$1.new"
	mv "$VT_STATE/disklabel.$1.new" "$VT_STATE/disklabel.$1"
}

# sd2a, a RAID partition, unlocks as sd3 with the label LINES.
crypt_stick() {
	add_partition sd2 "  a:            28.9G               64    RAID"
	echo sd3:5e6f7a8b9c0d1e2f >"$VT_STATE/bioctl.new"
	fx disklabel.sd3
}

t_mounter_fat() {
	stub_usbctl
	answers "$stick"
	with_tty "$VT_KSH" "$mounter"
	eq "offered: the stick, then a share" "$stick
🌐 Network share" "$(cat "$VT_STATE/menu.1")"
	logged '^usbctl mount /dev/sd2i /mnt/sandisk-32gen1 MSDOS$'
	logged '^notify-send 💾 Drive mounted\. /mnt/sandisk-32gen1$'
	notlogged '^doas'
}

t_mounter_known_disk() {
	# A disk with a DUID line under /mnt mounts there, through usbctl fstab;
	# another partition's line or one outside /mnt does not count.
	stub_usbctl
	printf '%s\n' '7b3d0e9f1a2c5b84.a /mnt/other msdos rw 0 0' \
		'7b3d0e9f1a2c5b84.i /home/x msdos rw 0 0' \
		'7b3d0e9f1a2c5b84.i /mnt/backup msdos rw,nodev,nosuid 0 0' >"$VT_STATE/fstab"
	answers "$stick"
	with_tty "$VT_KSH" "$mounter"
	logged '^usbctl fstab /mnt/backup$'
	logged '^notify-send 💾 Drive mounted\. /mnt/backup$'
	notlogged '^usbctl mount'
}

t_mounter_failed() {
	stub_usbctl
	echo 1 >"$VT_STATE/rc.usbctl"
	answers "$stick"
	with_tty "$VT_KSH" "$mounter"
	logged '^notify-send 💾 Mount failed\. sd2i \(MSDOS\)$'
}

t_mounter_softraid() {
	stub_usbctl
	crypt_stick <<'EOF'
label: SR CRYPTO
  a:            28.8G               64  4.2BSD   2048 16384 12960
  c:            28.8G                0  unused
EOF
	answers "$crypt"
	with_tty "$VT_KSH" "$mounter"
	has "offered: the locked volume" "$crypt" "$(cat "$VT_STATE/menu.1")"
	logged '^usbctl unlock sd2a$'
	logged '^notify-send 🔓 Decrypted\. sd3 unlocked\.$'
	logged '^usbctl mount /dev/sd3a /mnt/sr-crypto 4.2BSD$'
	eq "no second question" 1 "$(cat "$VT_STATE/dmenu.n")"
}

t_mounter_softraid_two_partitions() {
	stub_usbctl
	crypt_stick <<'EOF'
label: SR CRYPTO
  a:            8.0G               64  4.2BSD   2048 16384 12960
  c:            28.8G                0  unused
  d:            20.8G         16777280  MSDOS
EOF
	answers "$crypt" "💾 sd3d 20.8G MSDOS SR CRYPTO"
	with_tty "$VT_KSH" "$mounter"
	eq "which partition" "💾 sd3a 8.0G 4.2BSD SR CRYPTO
💾 sd3d 20.8G MSDOS SR CRYPTO" "$(cat "$VT_STATE/menu.2")"
	logged '^usbctl mount /dev/sd3d /mnt/sr-crypto-d MSDOS$'
}

t_mounter_softraid_typed_partition() {
	# The second question takes only a line it offered, like the first.
	stub_usbctl
	crypt_stick <<'EOF'
label: SR CRYPTO
  a:            8.0G               64  4.2BSD   2048 16384 12960
  c:            28.8G                0  unused
  d:            20.8G         16777280  MSDOS
EOF
	answers "$crypt" "💾 sd1j 2.0G 4.2BSD x"
	with_tty "$VT_KSH" "$mounter"
	notlogged '^usbctl mount'
}

t_mounter_unlock_failed() {
	stub_usbctl
	add_partition sd2 "  a:            28.9G               64    RAID"
	echo 1 >"$VT_STATE/rc.bioctl-unlock"
	answers "$crypt"
	with_tty "$VT_KSH" "$mounter"
	logged '^notify-send 🔒 Unlock failed\. sd2a$'
	notlogged 'Decrypted'
	notlogged '^usbctl mount'
}

t_mounter_typed_input() {
	# dmenu lets you type anything; only a line it offered is accepted.
	stub_usbctl
	answers "💾 sd9z 1G MSDOS typed"
	with_tty "$VT_KSH" "$mounter"
	answers "$stick x"
	rm "$VT_STATE/dmenu.n"
	with_tty "$VT_KSH" "$mounter"
	notlogged '^usbctl mount'
}

t_mounter_label_injection() {
	# The disklabel "label:" is 16 bytes the stick's maker chose. A written
	# "\n" there must not become a menu line naming the system disk's
	# unmounted partition sd1j; control characters are dropped.
	stub_usbctl
	esc=$(printf '\033')
	fx disklabel.sd2 <<EOF
label: x\nsd1j 2G 4.2BSD$esc
duid: 7b3d0e9f1a2c5b84
16 partitions:
  c:            28.9G                0  unused
  i:            28.9G               64   MSDOS
EOF
	answers
	with_tty "$VT_KSH" "$mounter"
	m=$(cat "$VT_STATE/menu.1")
	eq "one drive line and the share" 2 "$(printf '%s\n' "$m" | wc -l | tr -d ' ')"
	case $m in "💾 sd1j"*) fail "a menu line starts with 💾 sd1j: $m" ;; esac
	hasnt "no escape character" "$esc" "$m"
}

t_mounter_excludes() {
	# The system disk (even an unmounted partition of it), swap, the chunk
	# in use and a disk with no medium are never offered.
	stub_usbctl
	add_partition sd1 "  j:             2.0G        900000000  4.2BSD   2048 16384 12960"
	answers
	with_tty "$VT_KSH" "$mounter"
	m=$(cat "$VT_STATE/menu.1")
	for p in sd0a sd1 sd2c cd0; do
		hasnt "$p not offered" "$p" "$m"
	done
	notlogged '^usbctl probe sd1$'
}

t_mounter_attached_chunks() {
	# With two volumes attached, neither chunk is offered; another is.
	stub_usbctl
	add_partition sd2 "  a:            28.9G               64    RAID"
	add_partition sd2 "  b:            28.9G               64    RAID"
	fx bioctl <<'EOF'
Volume      Status               Size Device
softraid0 0 Online       256060162048 sd1     CRYPTO
          0 Online       256060162048 0:0.0   noencl <sd0a>
softraid0 1 Online        31004295168 sd3     CRYPTO
          0 Online        31004295168 1:0.0   noencl <sd2a>
EOF
	answers
	with_tty "$VT_KSH" "$mounter"
	m=$(cat "$VT_STATE/menu.1")
	hasnt "attached chunk not offered" "sd2a" "$m"
	has "free chunk offered" "🔒 sd2b" "$m"
}

t_mounter_nothing() {
	# No drive or phone: a network share is still offered.
	stub_usbctl
	setsysctl hw.disknames "sd0:4f2a19c07d3e8b61,sd1:9c1e5f7a3b2d4c68,cd0:"
	with_tty "$VT_KSH" "$mounter"
	eq "only the share" "🌐 Network share" "$(cat "$VT_STATE/menu.1")"
	notlogged '^usbctl (mount|nfs|sshfs)'
}

# Network shares: typed once, then offered again, newest first.
shares() { printf '%s\n' "${XDG_STATE_HOME:-$HOME/.local/state}/vertrice/shares"; }

t_mounter_nfs() {
	stub_usbctl
	answers "🌐 Network share" "nfs nas.local:/mnt/tank/media/"
	with_tty "$VT_KSH" "$mounter"
	eq "share is the last line" "🌐 Network share" "$(sed -n '$p' "$VT_STATE/menu.1")"
	logged '^usbctl nfs nas\.local:/mnt/tank/media/ /mnt/nas-local-media$'
	logged '^notify-send 🌐 Share mounted\. /mnt/nas-local-media$'
	eq "remembered" "nfs nas.local:/mnt/tank/media/" "$(cat "$(shares)")"
	notlogged '^doas'
}

t_mounter_sshfs_recent() {
	# A bare HOST:PATH asks how; the agent goes along; the newest is first.
	stub_usbctl
	mkdir -p "$(dirname "$(shares)")"
	printf '%s\n' "nfs nas:/tank" "sshfs me@box:" >"$(shares)"
	answers "🌐 Network share" "me@box:" sshfs
	SSH_AUTH_SOCK=/tmp/ssh-x/agent.1 with_tty "$VT_KSH" "$mounter"
	eq "recent offered" "nfs nas:/tank
sshfs me@box:" "$(cat "$VT_STATE/menu.2")"
	logged '^usbctl sshfs me@box: /mnt/box /tmp/ssh-x/agent\.1$'
	eq "newest first, once" "sshfs me@box:
nfs nas:/tank" "$(cat "$(shares)")"
}

t_mounter_share_refused() {
	# A failed or unknown kind of mount is not remembered.
	stub_usbctl
	answers "🌐 Network share" "smb nas:/tank"
	with_tty "$VT_KSH" "$mounter"
	notlogged '^usbctl (nfs|sshfs|smb)'
	echo 1 >"$VT_STATE/rc.usbctl"
	rm "$VT_STATE/dmenu.n"
	answers "🌐 Network share" "nfs nas:/tank"
	with_tty "$VT_KSH" "$mounter"
	logged '^notify-send 🌐 Mount failed\. nfs nas:/tank$'
	[ -f "$(shares)" ] && fail "failed share remembered"
	return 0
}

t_mounter_share_mounted() {
	stub_usbctl
	mounted "nas:/tank on /mnt/nas-tank type nfs (nodev, nosuid, intr, tcp)"
	answers "🌐 Network share" "nfs nas:/tank"
	with_tty "$VT_KSH" "$mounter"
	logged '^notify-send 🌐 Already mounted\. /mnt/nas-tank$'
	notlogged '^usbctl nfs'
}

t_mounter_phone() {
	# A phone mounts with simple-mtpfs where you say, through plain doas.
	stub_usbctl
	echo "1: Google Pixel 6" >"$VT_STATE/phones"
	mkdir "$T/phone"
	answers "📱1: Google Pixel 6" "$T/phone"
	with_tty "$VT_KSH" "$mounter"
	has "phone offered first" "📱1: Google Pixel 6" "$(sed -n 1p "$VT_STATE/menu.1")"
	eq "default mount point from the name" /mnt/google-pixel-6 "$(sed -n 1p "$VT_STATE/menu.2")"
	logged "^simple-mtpfs -o allow_other,nosuid,nodev -o fsname=simple-mtpfs-google-pixel-6 --device 1 $T/phone\$"
	logged "^notify-send 🤖 Android mounted\. Android device mounted to $T/phone\.\$"
	notlogged '^usbctl mount'
}

t_mounter_floats() {
	mounter </dev/null
	logged "^xterm -name mounter -geometry 72x8 -e $REPO/.local/bin/mounter\$"
	unmounter </dev/null
	logged "^xterm -name unmounter -geometry 72x6 -e $REPO/.local/bin/unmounter\$"
	notlogged '^doas'
}

# unmounter
mounted() { mount >/dev/null; printf '%s\n' "$@" >>"$VT_STATE/mounts"; }

t_unmounter_umounts() {
	stub_usbctl
	mounted "/dev/sd3a on /mnt/secure type ffs (local, nodev, nosuid)"
	answers "💾/mnt/secure (/dev/sd3a)"
	with_tty "$VT_KSH" "$unmounter"
	eq "offered: not the system disk" "💾/mnt/secure (/dev/sd3a)" "$(cat "$VT_STATE/menu.1")"
	logged '^usbctl umount /mnt/secure$'
	logged '^notify-send 💾 Drive unmounted\. /mnt/secure: safe to remove\.$'
	logged '^usbctl lock sd3$'
	notlogged '^doas'
}

t_unmounter_root_prefix_is_not_other_disk() {
	stub_usbctl
	mounted "/dev/sd10i on /mnt/usb type msdos (local, nodev, nosuid)"
	answers "💾/mnt/usb (/dev/sd10i)"
	with_tty "$VT_KSH" "$unmounter"
	has 'sd10 offered beside root sd1' '💾/mnt/usb (/dev/sd10i)' "$(cat "$VT_STATE/menu.1")"
	hasnt 'root sd1 excluded' '/dev/sd1a' "$(cat "$VT_STATE/menu.1")"
	logged '^usbctl umount /mnt/usb$'
	logged '^usbctl lock sd10$'
}

t_unmounter_busy() {
	stub_usbctl
	mounted "/dev/sd3a on /mnt/secure type ffs (local, nodev, nosuid)"
	echo 1 >"$VT_STATE/rc.usbctl"
	answers "💾/mnt/secure (/dev/sd3a)"
	with_tty "$VT_KSH" "$unmounter"
	logged '^notify-send 💾 Unmount failed\.'
	notlogged '^usbctl lock'
}

t_unmounter_typed_input() {
	# dmenu returns typed text too; only an offered line is unmounted.
	stub_usbctl
	mounted "/dev/sd2i on /mnt/usb type msdos (local, nodev, nosuid)"
	answers "💾/home (/dev/sd1k)"
	with_tty "$VT_KSH" "$unmounter"
	notlogged '^usbctl'
}

t_unmounter_phone() {
	stub_usbctl
	# The fuse line's form is assumed: fsname first.
	mounted "simple-mtpfs-google-pixel-6 on /mnt/phone type fuse (local, nodev, nosuid)"
	answers "📱/mnt/phone (simple-mtpfs-google-pixel-6)"
	with_tty "$VT_KSH" "$unmounter"
	logged '^usbctl umount /mnt/phone$'
	notlogged '^usbctl lock'
}

t_unmounter_shares() {
	# NFS and sshfs (FUSE under /mnt, no device) are offered; never locked.
	stub_usbctl
	mounted "nas:/tank on /mnt/nas-tank type nfs (nodev, nosuid, intr, tcp)" \
		"me@box: on /mnt/box type fuse (local)"
	answers "🌐/mnt/box (me@box:)"
	with_tty "$VT_KSH" "$unmounter"
	eq "both offered" "🌐/mnt/nas-tank (nas:/tank)
🌐/mnt/box (me@box:)" "$(cat "$VT_STATE/menu.1")"
	logged '^usbctl umount /mnt/box$'
	logged '^notify-send 🌐 Share unmounted\. /mnt/box$'
	notlogged '^usbctl lock'
}
