# shell-lsp-oksh

Shell-LSP fork for OpenBSD ksh (oksh/pdksh).

- Upstream: https://github.com/stubbedev/shell-lsp
- Pin: v0.5.27, commit `5a417fc0c43b3769e5d876666e5fa2fe7595f9e3`
- Patch: `shell-lsp-oksh.patch`
- Builder: `.local/bin/vertrice-shell-lsp-oksh`
- Checker: `.local/bin/shell-check`

The patch makes `ksh` mean OpenBSD ksh rather than ksh93, understands `set -A`
array assignments, and retains integer-only arithmetic diagnostics. SL2101
through SL2105 report associative arrays, name references, compound types,
ksh93 printf time formats, and array literals respectively.

## Offline candidate build

Prepare a separate pristine local upstream checkout at the exact pin. The
builder refuses tracked, staged, untracked and ignored files; it never repairs,
cleans, resets or fetches the source. Existing development checkouts must stay
intact. Select an installed native Go toolchain explicitly. Upstream requires
Go 1.27.3 or newer and prefers 1.27.4. Required Go modules must already be cached.
Missing toolchains or modules fail without network acquisition.

```sh
/path/to/package/.local/bin/vertrice-shell-lsp-oksh \
    --source /absolute/path/to/pristine-upstream \
    --output /absolute/path/to/new-candidate-directory \
    --go /absolute/path/to/go
```

The output parent must already exist and be trusted against concurrent mutation,
including mutation of the reserved candidate directory. The output itself must
not exist, even as an empty directory or dangling symlink. The builder archives
the pinned commit into private staging beneath that parent, checks/applies its
own packaged patch, runs bounded short dialect/lint/semantic tests, builds and
checks the version, then publishes `NEW_DIR/shell-lsp-oksh`. The gate excludes
the exhaustive ShellCheck oracle and adaptive performance-scaling test; it is
not the full upstream suite. It disables Go workspace,
persistent Go configuration, automatic toolchains, module proxy and checksum
network access. Environment variables are not an OS network sandbox; use only
trusted local source, build tools and module caches.

Normal failure or interruption removes staging and an owned empty reservation.
After publication the complete candidate remains. SIGKILL or power loss can
leave staging or an empty output directory; inspect it before removing it or
choose a different output name. Retrying never replaces an existing output.

Nothing is installed or activated. No HOME binary or alias is changed. Candidate
review and installation are separate owner decisions. `shell-check` checks the
already installed `$HOME/.local/bin/shell-lsp-oksh` with `check -f gcc`; it does
not build or install tools. The old no-argument automatic installer contract is
retired. Harness setup must not invoke it as an automatic provisioning step.

## Verification

From the source checkout, run the builder refusal/preservation cases:

```sh
.local/share/vertrice/tests/run shell_lsp
```

For a real candidate, run the native CLI, wrapper and stdio LSP probe:

```sh
python3 .local/share/vertrice/tests/shell-lsp-native.py \
    /absolute/path/to/new-candidate-directory/shell-lsp-oksh
```

Mocked build tests exercise orchestration and preservation, not Go correctness.
Native probes do not establish interactive editor, Crush worker or Pi runtime
adoption. Those harnesses have separate owners and approval boundaries.
