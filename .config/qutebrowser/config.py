# voidrice's Firefox tweaks (larbs.js), where qutebrowser has the setting.
c.completion.open_categories = ["searchengines", "quickmarks", "bookmarks", "filesystem"]  # no history suggestions
c.content.notifications.enabled = False  # no push notices
# The packaged external-picker defaults use ranger, not installed on OpenBSD.
# Keep other platforms' defaults and allow explicit :set overrides below.
import sys
if sys.platform.startswith("openbsd"):
    c.fileselect.handler = "external"
    c.fileselect.single_file.command = ["xterm", "-e", "lfpick", "single", "{}"]
    c.fileselect.multiple_files.command = ["xterm", "-e", "lfpick", "multiple", "{}"]
    c.fileselect.folder.command = ["xterm", "-e", "lfpick", "folder", "{}"]
config.load_autoconfig()  # last, so :set changes win
