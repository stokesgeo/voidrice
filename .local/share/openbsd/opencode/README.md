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
  lock pins, with `opentui.patch` (OpenBSD's headers and its threads);
  node-pty, compiled against the Node in use;
- `build.mjs`: the bundle and its assets, with upstream's Vite configuration.

- `opencode.patch`: openbsd-x64 as a Node target, and Node in place of
  Bun.file.
- `checks.md`: what Pi must check when it repairs each patch.
- `check.py`: the built OpenCode against a loopback provider: it must read a
  file and run a command.

Not there on OpenBSD: the web UI (`opencode web`; its build needs Bun), file
watching, the FFF file finder and the persistent PTY daemon (upstream ships
those only as Linux, macOS and Windows binaries). OpenCode runs without them,
as it does when they fail to load. Upstream's bundled ripgrep is not there
either: OpenCode uses the ripgrep package on PATH.

The `opencode` launcher gives OpenCode the agent guard's rules (`../guard`,
the ones Pi and Crush check) as permissions in `OPENCODE_CONFIG_CONTENT`,
made fresh at each start: what the guard lists as private is refused, and npm
and other installs, npm list edits and files outside the project are asked
about. Without the guard OpenCode does not start.

When a new release breaks one of the four patches (`opencode.patch`,
`node.patch`, `opentui.patch`, `node-pty.patch`: it does not apply, what it
patches does not build, or the check fails), `vertrice-patch-repair` has Pi
carry that patch onto a fresh copy of what it patches (`checks.md` has a page
for each), then proves Pi's patch by running the setup with `--patch`: the
whole build and check from a clean start. If that proof then fails in another
patch, that one is repaired the same way and proved with both. A repaired
patch replaces its file (review it as a change in the home repository) and is
installed. Either way the bar shows ⚠ and `cat
~/.local/state/vertrice/notices/NAME-repair` (`opencode`, `node`, `opentui` or
`node-pty`) names the report, in `~/.local/state/vertrice/reports`: what
failed, Pi's account, and how the patch changed. Remove that notice once read.
Pi repairs with Luna (`openai/gpt-6-luna`), or the `--model` pattern in
`~/.config/vertrice/repair-model`; its questions go to your viceroy (Sol),
which also reviews the repaired patch before it is built: anything but
"install" stops the repair, and the report says why. When the repair fails, or
there is no Pi, the current build stays and `notices/opencode` says why; fix
the patch by hand against that release (`vertrice-opencode-setup --tag vX.Y.Z`
to try one, `--patch FILE` to build with FILE in place of the patch of its
name).

Each generation keeps OpenCode's and OpenTUI's
licenses (MIT) beside the bundle; node-pty's is among its assets.
