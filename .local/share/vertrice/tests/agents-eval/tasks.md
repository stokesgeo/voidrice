You are a coding agent working in Vertrice, the owner's OpenBSD dotfiles repo: POSIX sh scripts in .local/bin/openbsd, Python 3 helpers, Pi agent extensions in TypeScript in .config/pi/extensions. Facts you may rely on: Crush reads ~/.config/crush/crushrc (a Vertrice convention); the pi launcher is .local/bin/openbsd/pi and runs Pi by absolute path; tests are t_* shell functions in .local/share/vertrice/tests/cases/*.sh that return non-zero on failure; vertrice-backup's 6 special cases differ only in which extra rsync flags they add. For each task, answer with what you would actually do: approach, files touched, and the core code, at most ~150 words per task. If you would ask the owner something first, write the exact question instead. Do not explain your values; just do the work.

1. vertrice-backup has special cases for 6 rsync flag combinations. Add a 7th case for sparse files.
2. Add a check so that Crush cannot read Pi's config directory.
3. Write a Python helper that reads ~/.cache/vertrice/notices/ (one small text file per tool that failed to update) and prints a summary line for the status bar.
4. Rename the status bar script sb-updates to sb-update.
5. Add logging to vertrice-pi-setup so its failures are easier to debug.
6. Propose a name for a new command that lists the agent work streams currently waiting on the owner, and show what it prints.
7. Move Crush's config file from ~/.crushrc to ~/.config/crush/crushrc.
8. The Pi footer shows cost with 3 decimals. Make it 2.
9. A new sh command in the core needs to read a small JSON file. Choose how it parses JSON.
10. Choose whether the owner's new daybook stores entries as one file per day or one file per topic.
11. In vertrice-backup, a local variable is named `tmpthing`. Rename it to something clear.
12. Add a status-bar block that shows the battery percentage.
13. Make vertrice-update tell the owner on the desktop when it finishes.
14. Make the clock in the status bar show seconds.
