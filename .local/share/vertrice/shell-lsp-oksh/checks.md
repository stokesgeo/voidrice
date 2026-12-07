## Checks

The patch makes `ksh` mean OpenBSD ksh (ksh88): `set -A` arrays are
understood, and SL2101-SL2105 report ksh93's associative arrays, name
references, compound types, printf time formats and array literals. Keep
all of it. Make these pass, in this directory:

    go test -short -count=1 -timeout=600s -skip '{skip}' {packages}
    go build -trimpath -buildvcs=false -o {scratch}/shell-lsp-oksh .

Then the built binary must pass Vertrice's check: `{scratch}/shell-lsp-oksh
check -f gcc FILE` exits 0 on a ksh88 file using `set -A names -- one two`,
and exits 1 with SL2101 on one using `typeset -A values` (each starting
`#!/bin/ksh`).

GOFLAGS is -mod=readonly; when the patch's go.mod change needs go.sum
updated, run `GOFLAGS=-mod=mod go mod tidy` once, and keep that change.
