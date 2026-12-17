# vertrice on OpenBSD

Vertrice adapts Luke Smith's voidrice to OpenBSD, using native tools and small
scripts: ksh, cwm, xterm, dmenu and a single status line. Packages add what base
lacks. The public environment supplies generic defaults, not personal profiles
or signed-in accounts. X220 and X210AI are target machines; X210AI hardware has
not yet been tested. A shared configuration is not evidence that every device
works.

## Day to day

Console login on the first virtual terminal starts X; xenodm is also supported.
Super+F1 lists the actual cwm bindings. The default wallpaper is a hotkey guide;
`setbg ~/.local/share/vertrice/KEYS.png` restores it after a personal choice.

- Super+Return opens a terminal; Super+Space searches apps and system actions;
  Super+d opens the cwm run menu.
- Super+w opens qutebrowser; Super+Shift+w joins Wi-Fi with `dmenuwifi`.
  Chromium is available separately as `chrome`.
- Super+a opens Pi; `crush` starts Crush, boxed to the project folder it runs in.
- `ipe-pi FILE` opens a live writing seat. Reading the live buffer, editing and
  explicitly saving it are separate actions.
- Super+F2 locks, Super+F5 opens the sndio mixer, Super+F7 selects displays,
  Super+F8 toggles Transmission and Super+F11 toggles the palette.
  Check hardware actions on the actual machine.
- Super+t is cwm's manual vertical tile. The session also tiles
  automatically with [cwm-autotile](../../src/cwm-autotile/README.md), built
  on the first login; if it cannot be built, cwm stays floating and a notice
  says so.

W3m supplies terminal browsing and HTML text rendering. Set `TERMINAL_BROWSER`
in `~/.config/shell/profile` to w3m, lynx or elinks and install the matching
package before a fresh login. That variable does not change the graphical
browser. Reloading a shell profile does not update an already-running X session.

The microphone and camera default to off. Enable them only for a chosen call
or recording and restore the intended state afterwards. Never weaken browser
TLS checks or sandbox settings to make a startup fault disappear.

## Start with useful work

Read `man vertrice` for keys, writing, dictionary, reminders, media and `bk`
backups. Optional applications are in `.local/share/openbsd/pkglist.extra`:
install only wanted workflows, then set up their data and accounts locally.
Compiler and TeX workflows need their own toolchains and run build commands
explicitly. Keep secrets out of prompts, source and transfer media.

See [post-install use](post-install.md) for practical checks and
[the assistants](assistants.md) for installing Pi and Crush and what they may
do. Updates install themselves: each night at 03:30, and after every reboot
with nobody logged in; on -current a new snapshot reboots the machine at
03:30 only if nobody has used it for 30 minutes, otherwise it waits a night
and the bar counts it. An encrypted root never reboots by itself: the bar
says the snapshot is staged, and it installs when you reboot. `vertrice status` says when each part last updated.
Update by hand with `vertrice update`; `vertrice help` lists Vertrice's other
commands.

The same repository supports a separate macOS desktop; `man vertrice` describes
its installer, permissions and keys.
