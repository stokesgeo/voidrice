## Checks

The patch has no tests of its own, and Bun, which upstream tests with, does
not run on OpenBSD. Read the code that calls what you changed, and keep the
TypeScript consistent with it (types, imports, exports). Do not install
anything: after you finish, the setup builds OpenCode with your patch from
scratch (packages, OpenTUI, node-pty, the bundle) and runs its check.
