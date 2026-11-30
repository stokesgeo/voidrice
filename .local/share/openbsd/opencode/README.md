# OpenCode on OpenBSD

`vertrice-opencode-setup` builds OpenCode (anomalyco/opencode) from its
upstream release, checks it and selects it; `opencode` runs it, and
`opencode update` runs the setup. `vertrice-update` runs it when OpenCode is
installed; it does nothing when the newest release at least a week old is
already built. OpenCode is optional: install `pkglist.extra` first (Zig for
OpenTUI, libffi for Node's FFI) and run `vertrice-install` once more (it
installs `vertrice-node-install` and makes `/usr/local/vertrice-build`).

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
- `known-good`: the release the patches are known to work with. A first
  install falls back to it.
- `check.py`: the built OpenCode against a loopback provider: it must read a
  file and run a command.

Not there on OpenBSD: the web UI (`opencode web`; its build needs Bun), file
watching, the FFF file finder and the persistent PTY daemon (upstream ships
those only as Linux, macOS and Windows binaries). OpenCode runs without them,
as it does when they fail to load.

When a new release breaks a patch, setup keeps the current build and the bar
shows ⚠; `cat ~/.local/state/vertrice/notices/opencode` says what failed. Fix the
patch against that release (`vertrice opencode setup --tag vX.Y.Z` to try
one), then update `known-good`. Each generation keeps OpenCode's and OpenTUI's
licenses (MIT) beside the bundle; node-pty's is among its assets.
