# shell-lsp-oksh

shell-lsp (https://github.com/stubbedev/shell-lsp) with a patch that makes
`ksh` mean OpenBSD ksh (ksh88) rather than ksh93: `set -A` arrays are
understood, and SL2101-SL2105 report ksh93's associative arrays, name
references, compound types, printf time formats and array literals.

`vertrice lsp setup` (run by `vertrice update`) builds the newest shell-lsp
release at least a week old with `shell-lsp-oksh.patch`, runs the short tests,
checks the binary and selects it as
`~/.local/share/vertrice-shell-lsp/current/shell-lsp-oksh`, keeping the one
before (`vertrice rollback lsp` goes back to it and skips this release until a
newer one). `shell-check FILE` and Pi's `shell_check` run that binary. When a
release breaks the patch, `vertrice-patch-repair` has Pi carry it onto that
release (`checks.md` says what must pass) and proves it with
`vertrice-lsp-setup --tag vX.Y.Z --patch FILE`; a repaired patch replaces
`shell-lsp-oksh.patch`, and `notices/shell-lsp-repair` names the report. Pi
repairs with Luna (`openai/gpt-6-luna`), or the `--model` pattern in
`~/.config/vertrice/repair-model`; its questions go to your viceroy (Sol),
which also reviews the repaired patch before it is built: anything but
"install" stops the repair, and the report says why.

Tests: `tests/run shell_lsp`; for a real build,
`python3 .local/share/vertrice/tests/shell-lsp-native.py BINARY`.
