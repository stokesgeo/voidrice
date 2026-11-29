
# The tracked Ghostty themes are what `theme` writes from x11/themes.
t_theme_ghostty_tracked() {
	for t in day night; do
		{ echo "# Written by ~/.local/bin/theme from x11/themes/$t: change it there."
		sed -n 's/^\*\.color\([0-9]*\): /palette = \1=/p; s/^\*\.foreground: /foreground = /p
			s/^\*\.background: /background = /p; s/^\*\.cursorColor: /cursor-color = /p' "$REPO/.config/x11/themes/$t"
		} | cmp -s - "$REPO/.config/ghostty/themes/vertrice-$t" || fail "ghostty vertrice-$t is stale: run theme on the Mac"
	done
	bg=$(sed -n 's/^\*\.background: //p' "$REPO/.config/x11/themes/night")
	grep -q "background = \"$bg\"" "$REPO/.config/dunst/dunstrc" || fail "dunstrc default is not the night background"
}
