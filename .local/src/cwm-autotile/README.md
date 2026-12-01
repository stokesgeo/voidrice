# First-master tiling for cwm on OpenBSD

This foreground Xlib client leaves cwm in charge. One eligible window fills
cwm's work area. With two or more, the oldest observed window occupies the
left 55%; the others share the right side vertically, oldest at the top. Close
the master to promote the oldest survivor; the last survivor expands. Layout
uses the configured cwm gap and each window's existing X border width.

## Test (checkout only)

On OpenBSD, from a checkout, the suite's `cwm_autotile` case runs
`.local/share/vertrice/tests/cwm-autotile/x-test.sh`:

```sh
.local/share/vertrice/tests/run cwm_autotile
```

The test builds the actual command with warnings as errors in a temporary
folder. It runs the checkout's unmodified `.config/cwm/cwmrc` on its own
cookie-authenticated Xvfb with TCP disabled and checks that an unauthenticated
client is rejected. It uses base/Xenocara tools and `xdotool` (test only).
It runs the actual `.xsession` with a disposable HOME and substitutes only its
unrelated X profile, bar, and D-Bus setup. Tests cover exact geometry, age and
close reflow, groups, exclusions, focus, fullscreen, stopping without restoring
geometry, topology refusal, duplicate starts, cwm exit and re-exec, session
termination even after the watcher has stopped, and floating fallback for a
missing, broken or disabled helper. The opt-out case leaves XDG_CONFIG_HOME
unset and uses ~/.config. Before starting cwm, a narrow fixture changes group
and state between proposal and send and checks for stale configure requests,
invalid window IDs and size-hint retry. Xvfb supplies the real identity reply;
the fixture substitutes replies to test non-identity, unreadable and pending-only
transforms because Xvfb cannot set them. The display, cookie, test clients and
build files are disposable.

## Deploy and build explicitly

Deploy `.config/x11/xinitrc` (the existing `.xsession` symlink target) and
`.local/src/cwm-autotile/` through the OpenBSD source workflow. They are selected
by the existing OpenBSD rules, not the Mac rules. The test files stay in the
checkout. From an OpenBSD shell, after source deployment:

```sh
(
    set -e
    src=$HOME/.local/src/cwm-autotile
    build=$(mktemp -d /tmp/cwm-autotile-build.XXXXXXXX)
    trap 'rm -rf -- "$build"' EXIT
    trap 'exit 1' HUP INT TERM
    cp "$src/Makefile" "$src/cwm-autotile.c" "$build/"
    (cd "$build" && make)
    mkdir -p "$HOME/.local/libexec"
    install -m 0755 "$build/cwm-autotile" "$HOME/.local/libexec/cwm-autotile"
)
```

No root, ports, compilation at login, or tracked binary. The installed binary
plus the deployed session script enables the watcher on the next OpenBSD cwm
login unless `${XDG_CONFIG_HOME:-$HOME/.config}/cwm/autotile.off` exists. Create
that marker before deploying if you want to postpone login activation. Remove
it to enable the next login. A missing or failed helper leaves cwm running;
look for diagnostics on session stderr (`~/.xsession-errors` under xenodm).
The session launches one watcher and does not restart it after failure, stop,
or cwm re-exec.

## Start or stop without restarting the session

In an X terminal **inside the intended cwm session**, using its existing
`DISPLAY` and authorization, run this in the foreground:

```sh
"$HOME/.local/libexec/cwm-autotile"
```

This works without deploying a new `.xsession` or removing the login opt-out.
If initial order matters, start from an excluded scratch terminal (`spterm`)
with other eligible windows closed. Windows already present or first seen in
one snapshot have no known relative age, including an ordinary launch terminal.
The initial layout can move existing windows immediately. Stop any running
copy of the old experiment first (Ctrl+C in its terminal). The adopted
version refuses a second copy on the same X display.

The watcher only requests X geometry. It does not send keys, warp the pointer,
force focus, or set maximize/fullscreen state. With cwm's pointer focus, moving
a window under the stationary pointer can change which window gets focus.
Focus and stacking changes alone do not reflow a tile. Manual geometry can be
overwritten at the next membership or group change.

To stop a foreground watcher, press **Ctrl+C** in its terminal. To stop either
kind from a terminal in the same X session, use:

```sh
"$HOME/.local/libexec/cwm-autotile" --stop
```

For persistent rollback, also create the marker and leave it in place:

```sh
touch "${XDG_CONFIG_HOME:-$HOME/.config}/cwm/autotile.off"
```

The marker alone does not stop a running watcher. Stopping prevents future
requests; it does not cancel requests already sent or restore old geometry.
The installed binary can be removed after stopping it; no cwm settings need
to be changed. In this cwmrc, **Super+U** opens the
window menu (including hidden windows), **Super+T** runs native vertical tile,
**Super+Shift+U** toggles maximize, **Super+F** toggles fullscreen, and
**Super+drag** moves a window manually. These are cwm commands, not watcher
controls.

## Limits

- Tested only on one OpenBSD Xvfb screen with one unrotated RandR 1.5 output
  and one monitor covering the root. No split, mirrored, scaled, rotated or
  external-display setup is supported. A reported screen/topology change stops
  the watcher; it also rechecks topology before moving anything and requires a
  readable, identity active CRTC transform. Stop before changing display
  configuration or restarting cwm.
- Before sending geometry requests, the watcher resamples the cwm identity,
  group, client list and eligibility (including borders and tile size checks),
  work area and topology, and discards the proposal if those checks disagree
  or relevant notifications have queued up. It retries from a fresh sample.
  cwm publishes group, map and state changes asynchronously and processes
  configure requests asynchronously. A transition can still land after the
  last check, before cwm acts, or between requests; the batch is not atomic
  and there is no rollback. Continuous changes can postpone tiling.
- Use **Super+1** through **Super+9** to show one group. cwm reports the
  current group, not a complete visible-group mask. The watcher pauses if it
  sees a viewable non-sticky managed client in a different group; empty or
  fully hidden extra groups cannot be detected. Do not use group toggles or
  group 0 for autotiling. Sticky/group-0 clients, the `vbar`, `spterm` and
  `spcalc` instances, ICCCM transients, and non-normal EWMH types are excluded.
  A dialog with neither a transient hint nor a special type can look normal.
- A viewable normal window marked fullscreen, maximized or frozen by cwm
  pauses layout. Keep such states off while using the watcher. Unexpected
  window states are excluded. Geometry is not snapped to character-cell
  increments or aspect hints; a slot that is too small for its borders or
  outside a client's declared minimum/maximum size suppresses the whole
  move. A `WM_NORMAL_HINTS` change can retry a blocked layout but does not
  reflow a layout already sent for the same group and eligible window set.
  The watcher handles at most 128 managed clients. It rejects root, `None`,
  and cwm's support window in the client list and does not subscribe to
  non-window or InputOnly IDs.
- No physical display, production application mix, or fresh desktop login has
  been tested. The Xvfb test is not desktop-session acceptance.
