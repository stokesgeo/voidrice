---
name: vertrice
description: >
  Load before changing or diagnosing this OpenBSD system or the owner's desktop.
  Use when editing any file in ~/.config/ (cwm, x11, shell, ksh, lf, mpd, dunst,
  pi, crush), ~/.local/bin/ (commands, statusbar/sb-* blocks, cron),
  ~/.profile, ~/.xsession, or Vertrice's system files (doas.conf, pf.conf,
  pkglist, root.cron). Triggers: window manager, key bindings, the X session,
  status bar, bar blocks, themes, day and night, fonts, wallpaper, terminal,
  shell and profile, PATH, mail accounts, updates, packages, doas, services,
  suspend, Wi-Fi, USB disks, Pi or Crush or Hermes or OpenCode config,
  "this laptop".
---
# Vertrice on this system

Start with `vertrice status`: OpenBSD version, the home repository's commit
and changes, installed Pi/Crush/Hermes/OpenCode, notices of failed updates, waiting
migrations and package updates, and when the system and the owner's files
last updated (flagged over 2 days). Updates are automatic: root at 03:30
(on -current an idle machine reboots into the new snapshot) and after every
reboot, the owner's part at 03:50 and after every reboot. `vertrice help` lists every Vertrice
command with its summary. Each is a script `vertrice-GROUP[-VERB]` on PATH that
`vertrice GROUP VERB ARGS` runs, described by `# vertrice:summary=` lines after
its shebang. Read a command's source before guessing
(`cat "$(command -v sb-clock)"`). `man vertrice` holds the depth: Session,
Keys, Machine settings, Mail, Themes, Updates, Install.

## Layers

- **Read only:** installed generations (~/.local/share/vertrice-pi, -crush,
  -hermes, -opencode: `current` and `generations/`), packages in /usr/local, OpenBSD
  base. Never edit them; change their source and let the setup rebuild.
- **The owner's home:** Vertrice's files in ~ are tracked by a bare repository
  (~/.local/share/vertrice.git), used through the shell's `config` command
  (`config diff`, `config status`, `config log`). Edit files in ~ directly;
  `config diff` shows the change against Vertrice's version, and
  `vertrice refresh FILE` puts one back (a backup is kept). Updates pull
  Vertrice's changes and refuse to overwrite files the owner changed. Stage
  named paths (`config add FILE`), never the whole home.
- **A dev checkout** (such as ~/Work/voidrice) is not the installed home:
  editing it installs nothing.

## How a change takes effect

| Changed | Takes effect | Check |
|---|---|---|
| a status block (`sb-*`) | next redraw, within 5 s; `sb-refresh` now | run the block: it prints one item or nothing |
| the block list in `sbar` | `vertrice restart bar` | the bar shows the new block |
| `~/.config/cwm/cwmrc` (keys, groups, gaps) | `vertrice restart cwm` (checks the file first) | the new key works |
| dunst | `vertrice restart dunst` | `notify-send test` |
| X session (`.xsession`, `x11/xinitrc`, `xprofile`, `xresources`) | next login | log out and in |
| shell profile, PATH, `kshrc` | a new login shell or terminal | `command -v NAME` |
| theme, day and night | `theme day`, `theme night`, `theme toggle` | the terminals change colour |
| Pi's extensions, skills, AGENTS.md (~/.config/pi, ~/.agents) | `/reload` in Pi, or a new session | `pi --print` in a scratch directory |
| Crush's config | a new Crush | `crush run` in a scratch project |
| a package list (`pkglist`, `pkglist.extra`) | the owner runs `doas pkg_add` | `pkg_info -e NAME` |
| a system file (doas.conf, pf.conf, root.cron) | `vertrice install` (as root, through doas), by the owner | read it back in /etc |

Read [references/openbsd-admin.md](references/openbsd-admin.md) before
changing a service, the firewall, logs, updates or cron.

## Privilege

Root work goes through `doas`. Agents cannot type passwords, and must not
change doas policy. The passwordless rules are `doas usbctl` (removable
disks) and `doas vertrice-node-install` (the Node OpenCode's setup builds
with). Anything else as root (packages, system files, `vertrice update`
without `--user`) is for the owner: give the exact command, and say why.

## Deciding where a change goes

1. Is there a Vertrice command for it? `vertrice help`.
2. Is it the owner's setting? Edit the file in ~ and apply it (table above).
3. Is it a package? Prefer OpenBSD packages; add it to `pkglist.extra` and
   give the owner the `doas pkg_add` line.
4. Is it a fix to Vertrice itself (a command, a default, a block)? Change it
   in the dev checkout with the coding-workflow skill; it arrives on the next
   update.
5. Is something broken? `vertrice status` first: notices say what failed and
   what is still running.

## Examples

- "Show seconds in the bar clock": edit `~/.local/bin/statusbar/sb-clock`
  (its `date` format), run it, then `sb-refresh`.
- "Bind Super+B to the browser": add a `bind-key` line to
  `~/.config/cwm/cwmrc`, then `vertrice restart cwm`.
- "Switch to the night theme": `theme night`.
- "Undo my changes to the bar clock": `vertrice refresh ~/.local/bin/statusbar/sb-clock`.
- "Why did the update fail?": `vertrice status`, then the notice it names
  (system failures: the "update failed" line, and root's mail).
- "Update everything": the owner runs `vertrice update`; an agent may run
  `vertrice update --user` (no root).
- "Set up a mail account": `vertrice mail add ADDRESS` (the owner types the password).
- "Remind me to return the library books on 3 October": add a line to
  `~/.calendar/calendar` in calendar(1)'s format, a date, a tab, the text
  (`Oct 3<TAB>Return the library books`); daily(8) mails each day's lines.
