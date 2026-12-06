# qutebrowser's config.py: it runs, and loads autoconfig.yml last.

t_browser_qutebrowser_config() {
	command -v python3 >/dev/null 2>&1 || skip "no python3"
	out=$(python3 - "$REPO/.config/qutebrowser/config.py" <<'EOF'
import sys
class C:
    def __init__(self, p=""): object.__setattr__(self, "p", p)
    def __getattr__(self, n): return C(self.p + "." + n if self.p else n)
    def __setattr__(self, n, v): print(self.p + "." + n)
class Config:
    def load_autoconfig(self): print("load_autoconfig")
exec(open(sys.argv[1]).read(), {"c": C(), "config": Config()})
EOF
) || fail "config.py failed: $out"
	expected="completion.open_categories
content.notifications.enabled"
	if [ "$VT_HOST" = OpenBSD ]; then
		expected="$expected
fileselect.handler
fileselect.single_file.command
fileselect.multiple_files.command
fileselect.folder.command"
	fi
	eq "settings, then autoconfig.yml" "$expected
load_autoconfig" "$out"
}

# qutebrowser's file picker is lf (lfpick): its own lf, no history, the
# choice written to the file qutebrowser names.
t_browser_lfpick() {
	printf '#!/bin/sh\nfor a; do printf "[%%s]" "$a"; done >"$VT_STATE/lf.argv"\n' >"$T/bin/lf"
	chmod +x "$T/bin/lf"
	echo stale >"$T/pick"
	lfpick single "$T/pick"
	eq 'single file' "[-single][-command][set nohistory][-selection-path][$T/pick][-command][map <enter> open]" \
	    "$(cat "$VT_STATE/lf.argv")"
	[ -s "$T/pick" ] && fail 'an old choice was left for qutebrowser'
	lfpick folder "$T/pick"
	has 'folders only' '[set dironly]' "$(cat "$VT_STATE/lf.argv")"
	has 'Enter picks the folder' '[map <enter> :pick-dir; quit]' "$(cat "$VT_STATE/lf.argv")"
	status=0
	lfpick other "$T/pick" 2>/dev/null || status=$?
	eq 'unknown mode refused' 1 "$status"
}
