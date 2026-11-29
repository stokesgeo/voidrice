# Hermes external native runtime

This optional OpenBSD integration prepares pinned source and launches it with an
explicitly provisioned external interpreter. It is not a managed installer,
portable native dependency build, update channel or OS sandbox. Deployment and
runtime admission require separate owner approval. No account state is shipped.

## Source

`source.json` binds the public upstream commit, complete downstream patch,
source manifest and dependency lock. The patch preserves the native gateway,
browser and downstream desktop-theme work, and refuses unsupported managed
package operations and source updates on OpenBSD. The theme marker environment
variable is a downstream integration, not an upstream configuration contract.
Upstream licenses remain in the reconstructed source; no runtime is redistributed.

Use an existing clean upstream checkout at the pinned commit and a new child of
a user-owned mode-0700 directory. The tool performs no fetch, build or install:

```sh
python3 prepare.py prepare --upstream /absolute/clean/upstream --destination /absolute/private/source
python3 prepare.py check --source /absolute/private/source
```

`prepare --runtime` explicitly creates a new CLI/gateway source snapshot using
the pinned projection of upstream bundle inert development trees. Full source is
still the default. Verification accepts either complete exact file inventory,
never a filtered view of a larger observed tree. Runtime snapshots do not include
tests, web/desktop products or build scripts; those capabilities are not qualified.

Preparation refuses existing output and dirty/mismatched input without cleanup.
A failed preparation may retain partial output for inspection. Select another new
destination after resolving the failure; do not reset an owner's source tree.
Identity verification is not dependency admission, vulnerability scanning or proof
that the historical wheels were built from the subsequently verified archives.

## External runtime and state

After separately qualifying native prerequisites, create a user-owned regular
`$XDG_CONFIG_HOME/vertrice/hermes.toml` (default `$HOME/.config/vertrice/hermes.toml`).
Do not put credentials in this file. Example paths are placeholders:

```toml
source = "/absolute/private/source"
python = "/absolute/native-venv/bin/python"
libraries = ["/absolute/native/lib", "/usr/local/lib/eopenssl35"]
state = "/absolute/private/hermes-state"
runtime = "/absolute/private/hermes-runtime"
```

Source, state and runtime must not overlap. State and runtime must already exist
as user-owned mode-0700 directories without symlink traversal. Profile-shaped
state paths are refused because they change Hermes's dependency root. Library
paths and ancestors must be root/current-user-owned, not group/other-writable,
and free of symlink traversal. The wrapper starts Python in isolated mode. The
launcher uses state as both HOME and HERMES_HOME, scrubs inherited credentials
and Python import controls, disables lazy dependency installation, and derives the desktop marker
from the original HOME before replacement. An explicit marker or light/dark
override is preserved. It does not change provider, model or permission settings.
PM state for this source is refused rather than allowed to replace the external
interpreter's dependency ownership. No automatic adoption of a spike runtime is
performed. `hermes --vertrice-check` imports required native modules and checks
libheif 1.23.7; it executes the supplied interpreter and therefore requires prior
runtime qualification. It is not a static admission command.

The demonstrated runtime is OpenBSD 8.0 amd64, CPython 3.14, private libheif
1.23.7 and OpenSSL 3.5 libraries. System libde265, AOM, C++ and other shared-library
ABIs are external prerequisites. Wheels alone are insufficient. The historical
pillow-heif link adjustment embeds an absolute private library path and is not a
portable build recipe. `rebuild.py` supplies an explicit hash-bound offline
sdist-to-wheel recipe with staged inputs and OpenBSD pledge socket denial. Its
`error` promise returns ENOSYS for prohibited operations; it does not grant
network access or claim filesystem isolation. Interpreter/backend/toolchain/native
inventories are owner-controlled before/after snapshots, not immutable consumption
proof. Full native dependency rebuilding and historical provenance remain distinct.
Do not run historical version-based builders as an installer or weaken gates.

`closure.py` selects the actual native application root/groups/extras from uv.lock.
It is not artifact admission. The downstream `pm.native_wheels.build` operation
constructs a new external venv from an explicit hash-bound wheel closure and a
separately qualified pip wheel. It never repairs an existing environment, downloads
inputs, resolves dependencies, builds sources, or changes managed PM support.
Its post-install metadata check reads data without executing installed startup
hooks. Root/group selection and external artifact qualification remain explicit.

`bytecode.py prepare` compiles selected source and runtime Python into a separate
checked-hash cache with exact coverage. Configure optional `cache` and
`cache_sha256` together using the emitted receipt SHA256. Every cached launch
validates the source profile, venv/interpreter and complete executable cache
inventory. Validation failure never falls back. The cache is not authenticated by
its local receipt alone. Failed preparation retains partial output without a valid
receipt; choose a new output after diagnosis. No arbitrary pyc is excluded from
source verification. External stdlib and native-library provenance remain runtime
qualification boundaries. Cache consumption and total launcher timing require
separate tests; compilation alone does not establish fast or successful startup.

## Supported and unqualified boundaries

Historical native fixtures demonstrated CLI/gateway tools, persistence, restart,
resume, timeout and session interruption, plus Chromium/CDP browser and default
skin theme slices. These are not live-provider or full interactive acceptance.
A fresh finishing-run reliability attempt exceeded its 90-second cold import
budget before readiness; its owned process was interrupted and exited by signal.
That run is failed, not another successful reliability receipt. Later bounded
import traces completed and identified eager import cost. A three-per-arm
alternating fresh-process trial on identical runtime inputs measured gateway
module-import medians of 27.09 seconds without staged caches and 13.81 with them.
This is not daemon readiness, total launcher latency or a guaranteed speedup under
arbitrary load. Full authenticated cache validation separately took 25-43 seconds
in observed runs. End-to-end qualification must retain those costs and failures.

Managed PM install, repair and updates are refused; help remains available.
Only the explicit offline native-wheel build operation described above is a
qualified external assembly path. Other direct internal Python APIs and shell
bootstrap scripts are not qualified launch routes. Do not run stock activation/install/update scripts on this runtime.
Dashboard password auth without hashlib.scrypt, Relay, managed Node consumers,
rc.d integration, real-provider TLS/streaming, physical day/night visual acceptance,
and clean-machine native builds remain unsupported or unqualified. No password
hash, TLS verification or browser sandbox safeguard is weakened.

Regression cases are repository-only under `.local/share/vertrice/tests`; run the
`hermes`, `select` and `packaging` prefixes from the source checkout. Source
preparation tests use synthetic local Git fixtures, not a real provider. The
Hermes upstream suite requires a separately qualified test interpreter with
pytest through `scripts/run_tests.sh`; absence of that interpreter is not a pass.
