# patch repair: real git and patch, a stand-in Pi; an unpacked release, a -p0 patch.
t_patch_repair() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	python3 "$REPO/.local/share/vertrice/tests/patch-repair.py" 2>&1 || fail 'vertrice-patch-repair checks'
}
