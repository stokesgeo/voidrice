# Optional retained OpenCode 2.3.0 handoff

This source-only helper preserves an exact existing OpenBSD/amd64 artifact. It is
not a clean build, dependency fetcher, general installer, updater or runtime
admission gate. It ships no application bundle, native binary, Node runtime,
dependency tree, manifest export, credentials or sessions. Ordinary repository
installation must not execute it or publish its launcher automatically.

The helper requires Python 3 with Unix `fcntl` and `O_NOFOLLOW`. The launcher
requires OpenBSD shell/stat semantics. Read [support.md](support.md) before use.
Identity pins are in [installed/pins.json](installed/pins.json); they are not
fresh security, advisory, signature or license-completeness evidence.

## Explicit handoff

Use a trusted, quiescent source tree and destination parents. Set `E` to this
source directory's absolute path, `SOURCE` to the already-admitted retained
2.3.0 distribution, and `ARTIFACT` to an **absent** path outside the checkout
under an existing owned directory that is not group/world writable. Export can
copy tens of thousands of files; it is never implicit.

```sh
python3 "$E/installed/retained.py" export --source "$SOURCE" \
  --launcher "$E/installed/opencode" --destination "$ARTIFACT"
python3 "$E/installed/retained.py" verify --artifact "$ARTIFACT"
```

Only `opencode.mjs`, `assets/` and `node_modules/` are exported. Top-level `bin/`
and documentation are excluded. Every retained regular file's path, hash, size
and mode, and every retained directory's mode, participate in the tree pin.
No manifest-supplied path is used for traversal. The helper never executes Node,
loads native assets, fetches packages, runs lifecycle scripts or discovers profiles.

For a separately authorized empty destination, set `TARGET_HOME` explicitly.
Its `.local/lib/opencode`, `.local/bin/openbsd` and `.local/share` parents must
already exist. The exact pinned executable Node must already be provisioned at
`/usr/local/libexec/opencode-openbsd-probe/node`. It must remain under `/usr/local`
for OpenBSD executable-memory/wxallowed requirements: do not relocate it into
HOME, replace system Node or change W^X policy. System-library and native-asset
admission are external prerequisites, not performed by this helper.

```sh
python3 "$E/installed/retained.py" install --artifact "$ARTIFACT" \
  --destination "$TARGET_HOME/.local/lib/opencode/2.3.0"
python3 "$E/installed/retained.py" profile --home "$TARGET_HOME"
python3 "$E/installed/retained.py" publish --artifact "$ARTIFACT" --home "$TARGET_HOME"
```

`install` refuses any existing version destination. `publish` separately rechecks
the installed tree and runtime pin, then exclusively hard-links the exact launcher
without replacing an existing command. Neither changes PATH or shell startup.
The launcher fixes the version path, uses real HOME and allowlisted caller
settings, and keeps application state under `.local/share/opencode-openbsd`.
It is not an offline probe, OS sandbox or complete egress policy. Do not run
these commands on an existing live installation as an update.

`profile` creates private 0700 directories plus an absent-only 0600
`config/opencode/service.json` containing `{"disabled":true}`. Existing service
files are refused without reading them; no other profile files are inspected or
copied. This is uncredentialed initialization, not account/session migration.

## Failure boundaries

Parent traversal, symlink components or entries, multiply linked files, special
files and special mode bits are rejected. Trusted, quiescent parents and sources
are required; this does not defend against a malicious concurrent same-UID
process. Parent-directory locks serialize cooperating handoffs. A verified stage
is renamed on the same filesystem; ordinary failures remove only that attempt's
unique `.retained-*` stage. Preexisting similarly named directories are untouched.
After SIGKILL or power loss, inspect and remove only the interrupted attempt's
unpublished stage before retrying. There is no fsync/durability promise or
multi-command rollback: an installed bundle remains if later initialization or
publication fails. Partial profile initialization is retryable only while the
service file is absent; an existing file requires explicit review.

## Migration context, not a rebuild recipe

The retained entry already contains the two Node-compatible polling delays in
[patches/migration-overlay.patch](patches/migration-overlay.patch). The equivalent
[patches/migration-overlay.bundle.patch](patches/migration-overlay.bundle.patch)
only applies to the historical guarded original bundle SHA-256
`ac4657a4575fcde42ed1fe7c816e4d6eba69fca9277680dbda6293127adc5343`.
That patch yields the migration-fixed hash recorded in `installed/pins.json`.
The installed entry differs from that candidate solely by removing the static
`import "./probe-guard.mjs"; ` prefix. These patches preserve provenance; do not
apply them to an installed or different-version entry. They do not reconstruct
the complete retained tree, runtime or native prerequisites. No older build-port
experiment, dependency locks or scratch directory is required by this helper.

OpenCode patch context is MIT-licensed under [LICENSE.opencode](LICENSE.opencode).
The helper's export is not a redistribution-license assembler: the source's
root notices are excluded, and this notice does not license Node, native assets
or all dependencies. Any separately authorized artifact redistribution must
preserve applicable notices and independently check licensing/source obligations
for the complete payload and external runtime. No compiled payload is distributed
with these sources.

## Bounded checks

```sh
PYTHONDONTWRITEBYTECODE=1 python3 "$E/installed/test_retained.py" -v
ksh -n "$E/installed/opencode"
sh -n "$E/installed/opencode"
```

The eight synthetic tests cover export/verify/install/profile/publication,
mode preservation, collisions, symlinks/hard links/FIFOs/special modes, tamper,
extra roots, manifest traversal, partial-copy cleanup/retry, private-profile
permissions, service-file preservation, wrong versions/runtime rejection and
actual CLI rejection of unpinned input. Only in-process fixtures replace pins
and mock runtime checks; there is no CLI pin bypass. These tests do not execute
the launcher, native inputs or provider requests and do not qualify a clean
machine or existing account. Full real export is intentionally not part of the
routine regression case.
