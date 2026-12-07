# OpenCode on OpenBSD

`vertrice-opencode-setup` builds OpenCode (anomalyco/opencode) from its
upstream release, checks it and selects it; `opencode` runs it, and
`opencode update` runs the setup. `vertrice-update` runs it, so the first
update installs OpenCode; it does nothing when the newest release at least a
week old is already built. Its packages are in `pkglist` (Zig for OpenTUI, libffi for
Node's FFI, xz for Node's source), and `vertrice-install` installs
`vertrice-node-install` and makes `/usr/local/vertrice-build`.

OpenCode runs on Node 26.4 or newer with FFI (`node:ffi`, for OpenTUI's
native renderer). OpenBSD's Node is older, so until it is new enough the
setup builds the Node upstream builds with, from nodejs.org's source, with
`node.patch`: OpenBSD's port patches, rebased; libffi calls instead of FFI's
fast stubs, which lack the landing pads IBT needs; and IBT off for this Node
alone, because OpenTUI's library is Zig, which emits no landing pads (remove
that once Zig does). Node's JIT needs a wxallowed filesystem, so Node builds
in `/usr/local/vertrice-build` and `vertrice-node-install`, which doas runs
without a password, puts it in `/usr/local/libexec/vertrice/node`. A build
takes about 95 minutes on 4 GB: once at the first setup, and again, in the
nightly update, only when the version or `node.patch` changes. When
OpenBSD's Node is new enough and has FFI, the setup uses it and builds none.

The rest follows upstream's own Node build (`script/build-node.ts
--bundle-only`), without Bun:
- the packages in the release's `bun.lock`, from the npm registry, each
  checked against the lock's sha512, with upstream's patches to them and no
  install scripts;
- OpenTUI's native library, built with Zig from the source of the version the
  lock pins, with `opentui.patch` (OpenBSD's headers, its threads, and Zig
  0.17.1); node-pty, compiled against the Node in use;
- `build.mjs`: the bundle and its assets, with upstream's Vite configuration.

- `opencode.patch`: openbsd-x64 as a Node target, and Node in place of two
  calls to Bun.
- `checks.md`: what Pi must check when it repairs `opencode.patch`.
- `check.py`: the built OpenCode against a loopback provider: it must read a
  file and run a command.

Not there on OpenBSD: the web UI (`opencode web`; its build needs Bun), file
watching, the FFF file finder and the persistent PTY daemon (upstream ships
those only as Linux, macOS and Windows binaries). OpenCode runs without them,
as it does when they fail to load.

The `opencode` launcher gives OpenCode the agent guard's rules (`../guard`,
the ones Pi and Crush check) as permissions in `OPENCODE_CONFIG_CONTENT`,
made fresh at each start: what the guard lists as private is refused, and npm
and other installs, npm list edits and files outside the project are asked
about. Without the guard OpenCode does not start.

When a new release breaks `opencode.patch` (it does not apply, or the bundle
or the check fails), `vertrice-patch-repair` has Pi carry it onto it in a fresh clone
(`checks.md` says what Pi must make pass), then proves Pi's patch by running
the setup with `--patch`: the whole build and check from a clean start, with no
second repair. A repaired patch replaces `opencode.patch` (review it as a
change in the home repository) and is installed. Either way the bar shows ⚠
and `cat ~/.local/state/vertrice/notices/opencode-repair` names the report, in
`~/.local/state/vertrice/reports`: what failed, Pi's account, and how the
patch changed. Remove that notice once read. Pi
uses its default model, or the `--model` pattern in
`~/.config/vertrice/repair-model`: a slow local model will not finish a
repair in its three hours. When the repair fails, or there
is no Pi, the current build stays and `notices/opencode` says why; fix the patch
by hand against that release (`vertrice-opencode-setup --tag vX.Y.Z` to try one). A failure in Node, OpenTUI or node-pty is not the patch's: it
says what failed and the current build stays.

Each generation keeps OpenCode's and OpenTUI's
licenses (MIT) beside the bundle; node-pty's is among its assets.
