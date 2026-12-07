## opencode.patch

The patch has no tests of its own, and Bun, which upstream tests with, does
not run on OpenBSD. Read the code that calls what you changed, and keep the
TypeScript consistent with it (types, imports, exports). Do not install
anything: after you finish, the setup builds OpenCode with your patch from
scratch (packages, OpenTUI, node-pty, the bundle) and runs its check.

## node.patch

This is Node's source from nodejs.org, the version OpenCode builds with, and
the patch is OpenBSD's port patches (ports lang/node) plus FFI through libffi
and -z nobtcfi; its explanation says why each is there. Keep every one:
OpenBSD's W^X, IBT and retguard need them, and OpenCode needs FFI. A whole
Node build takes hours, longer than you have: configure it, then build only
the objects your change touches, or check the change by reading the code
around it. After you finish, the setup builds the whole of Node with your
patch and checks it has FFI, then builds and checks OpenCode on it.

## opentui.patch

This is OpenTUI's native library (Zig), from the commit the OpenTUI version
OpenCode pins was built from. Build it as below, with its output in the
scratch directory, until it builds; then remove anything you left here.
After you finish, the setup builds it again and OpenCode on it, and runs
OpenCode's check.

## node-pty.patch

This is node-pty, the version OpenCode pins, with its dependencies, and
Node's headers beside it (../headers). Build it as below until it builds;
then remove build/ and anything else you left here. After you finish, the
setup builds it again and OpenCode with it, and runs OpenCode's check.
