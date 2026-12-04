# shell-lsp-oksh

shell-lsp (https://github.com/stubbedev/shell-lsp) with a patch that makes
`ksh` mean OpenBSD ksh (ksh88) rather than ksh93: `set -A` arrays are
understood, and SL2101-SL2105 report ksh93's associative arrays, name
references, compound types, printf time formats and array literals.

`vertrice shell lsp setup` (run by `vertrice update`) builds the pin in
`.local/bin/openbsd/vertrice-shell-lsp-setup` with `shell-lsp-oksh.patch`,
runs the short tests, checks the binary and selects it as
`~/.local/share/vertrice-shell-lsp/current/shell-lsp-oksh`, keeping the one
before. `shell-check FILE` and Pi's `shell_check` run that binary. To move
the pin, change the tag and commit there and refresh the patch.

Tests: `tests/run shell_lsp`; for a real build,
`python3 .local/share/vertrice/tests/shell-lsp-native.py BINARY`.
