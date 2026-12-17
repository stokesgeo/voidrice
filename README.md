# vertrice

[voidrice](https://github.com/LukeSmithxyz/voidrice) adapted to OpenBSD:
ksh, cwm, xterm, dmenu and small scripts for writing, browsing, mail, media
and system maintenance, with the Pi and Crush assistants; account sign-in
stays local. Base system first; packages supply what base lacks.

The OpenBSD target includes ThinkPads X220 and X210AI. X210AI hardware has not
yet been tested; installation does not establish hardware compatibility.
The same repository supports Apple-silicon Macs with Ghostty, AeroSpace and
SketchyBar. Each system selects its own files.

## Install on OpenBSD

Vertrice configures an existing OpenBSD installation; it does not install the
OS or firmware. Review the scripts before running them. Use a local console:
the system installer replaces configuration and firewall rules, can interrupt
inbound SSH, and does not roll back earlier changes after a failure.

Fetch the bootstrap and read it:

    ftp -o /tmp/bootstrap https://raw.githubusercontent.com/stokesgeo/voidrice/master/.local/share/openbsd/bootstrap

Then run it as root:

    doas sh /tmp/bootstrap

or, before doas is set up, `su -` and `sh /tmp/bootstrap`. It installs Git,
puts Vertrice's files in the home of the first user (uid 1000; name another
as its argument) and runs `~/.local/bin/vertrice-install`. Run it again to
reapply the system half; a home that has Vertrice's files is left as it is.

**The checkout replaces files of the same name.** On an existing account, save
the files you want to keep first.

Return to the ordinary user and install the assistants (the nightly update
does it too):

    vertrice update --user

It installs Pi, Crush, Hermes and OpenCode, each at its newest release at least
a week old, and does the same for each new release, keeping the previous one.
`vertrice rollback TOOL` goes back to that one and skips the release it
leaves until a newer one comes.
Pi is stock Pi from npm (install scripts off, registry signatures checked),
checked with Vertrice's extensions in `~/.config/pi`. Crush is built with
Vertrice's patch, checked and selected. OpenCode's first build takes about 95
minutes on 4 GB. `crush` runs Crush boxed with unveil(2): it sees the
project you start it in, its own settings and the system, not the rest of your
home. Sign in to the provider inside Crush. See
[Crush on OpenBSD](.local/share/openbsd/crush/README.md).

A build output alone is not an installation; see
[the assistants](.local/share/vertrice/assistants.md) for sign-in and a first
check. Software checks do not establish hardware compatibility or successful
account access.

Review local settings and reboot when ready. See
[post-install use](.local/share/vertrice/post-install.md) for fresh login,
local sign-in and practical checks.

## Daily use

[openbsd.md](.local/share/vertrice/openbsd.md) covers the desktop: keys,
browsers, writing, tiling, the wallpaper key guide and optional applications.
`man vertrice` has the depth; `vertrice help` lists Vertrice's commands. [The assistants](.local/share/vertrice/assistants.md)
says what Pi and Crush are given and where their boundaries are.

## Updates

Run `vertrice update`: it installs base errata, package and firmware updates
as root, then pulls Vertrice's files into your home and updates Crush and
Neovim's plugins. Cron runs it nightly and mails you if it fails. Details:
vertrice(7), Updates.

## macOS

Review and merge selected files before checkout on an existing Mac. With Git
installed, as your user:

    git clone --bare https://github.com/stokesgeo/voidrice.git ~/.local/share/vertrice.git
    cd ~/.local/share/vertrice.git
    git show HEAD:.local/share/darwin/sparse-checkout | git --work-tree=$HOME sparse-checkout set --no-cone --stdin
    git --work-tree=$HOME checkout -f
    git config status.showUntrackedFiles no

Run `~/.local/bin/vertrice-install` as your user, not root; `--keep-shell`
retains your login shell.
See the manual's Mac section for desktop permissions and keys. Existing sleep
and password-delay settings are preserved; display-off does not promise locking.

## Development

`~/.agents` holds the instructions and skills every assistant loads; the
owner's records (streams, decisions, daybook) are kept in
`~/.local/share/agents`, outside the repository.

Run `.local/share/vertrice/tests/run` from a repository checkout. Tests are not
first-login tasks and do not establish hardware compatibility. The public tree
contains code, generic defaults and tests, not private profiles, credentials,
task records or development notes. Review publication content and Git history
for secrets; removing a file at the tip does not remove earlier copies.

## Credits

Built on voidrice by Luke Smith and its contributors. Repository scripts are
licensed under GNU GPL version 3; see [LICENSE](LICENSE). Separately licensed
third-party components retain their own licenses and notices; consult each
component's license for its terms, including redistribution. The native Crush
source uses FSL-1.1-MIT, not a blanket MIT license; bundled vimbubble notices
retain their MIT terms.

Retained artwork and Mac default: Thomas Thiemeyer, *The Road to Samarkand*.
The OpenBSD default is the Vertrice key guide.
