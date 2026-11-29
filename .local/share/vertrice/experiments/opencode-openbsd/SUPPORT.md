# Retained-artifact support boundaries

| Capability | Scope / evidence |
|---|---|
| Retained handoff | Exact 2.3.0 OpenBSD/amd64 pins only; eight synthetic safety tests exercise helper behavior. Not a clean-machine qualification. |
| Export / verify | Python stdlib only; covers bytes, paths and modes in the three explicit roots. Identity is not fresh safety admission. |
| Install / publish | Requires preexisting admitted executable Node and matching OS libraries; refuses replacement. Does not run the runtime. |
| Profile | New uncredentialed private directories only; existing service file is a review boundary. No account/session migration. |
| TUI / provider / continuation | Not exercised by these packaging tests. No authenticated or visual acceptance claim. |
| Ordinary terminal API / interactive terminal | Depends on retained node-pty and OS PTY support; not qualified by this source handoff. |
| Persistent PTY daemon | Not supplied or provisioned. No daemon-present support claim. |
| Plugins / project configuration / model catalog fetch | Disabled by the retained launcher. |
| Claude Code integration / watchers / FFF | Disabled; unsupported. |
| Managed services / external servers / pairing / self-update / uninstall | Rejected by the launcher; unsupported. |
| Other releases, architectures or operating systems | Unsupported; no pin override or upgrade path. |
| Offline or sandboxed operation | Not promised. The launcher has no probe guard or OS sandbox. |
| Build / native provisioning / package acquisition / deployment | Outside this helper; requires separate authorization and fresh input admission. |

## External prerequisites

The exact Node path and hash are in `installed/pins.json`. The launcher requests
`--experimental-ffi --use-system-ca` and uses `/etc/ssl/cert.pem` and `/etc/ssl`.
An unexpected `/etc/opencode` is rejected. Profile directories must belong to
the caller and be mode 0700. The target must support OpenBSD's executable-memory
policy at the pinned `/usr/local` location. Merely copying a binary into HOME is
not a substitute; this helper does not provision or relax system policy.

Non-executing ELF metadata inspection of the retained inputs identified these
Node shared-library dependencies (ABI versions matter):

```text
libz.so.7.2 libuv.so.5.3 libsimdutf.so.0.7 libcares.so.4.5
libnghttp2.so.0.24 libnghttp3.so.3.7 libffi.so.2.7
libcrypto.so.37.0 libssl.so.37.0
libicui18n.so.23.0 libicuuc.so.23.0 libicudata.so.23.0
libexecinfo.so.5.0 libc++.so.13.0 libc++abi.so.10.0
libpthread.so.28.1 libm.so.10.1 libc.so.104.0
```

The retained `assets/native-openbsd/libopentui.so` declares `libm.so`,
`libpthread.so` and `libc.so`. The retained
`assets/node-pty/build/Release/pty.node` declares `libutil.so.22.0`,
`libc++.so.13.0`, `libc++abi.so.10.0`, `libpthread.so.28.1` and `libm.so.10.1`.
These declarations are not a complete transitive library inventory or proof
that another machine resolves them. Native assets and dependency contents must
already be admitted as part of the exact pinned tree; no native input needs
execution to run the synthetic tests.

Runtime licenses and all third-party notices remain obligations of any separate
payload distribution; [LICENSE.opencode](LICENSE.opencode) covers only OpenCode
material, not the full runtime/dependency collection. This source handoff is not
an artifact-redistribution license clearance.
