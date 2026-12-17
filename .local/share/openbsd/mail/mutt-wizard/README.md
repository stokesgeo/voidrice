# mutt-wizard for OpenBSD

Luke Smith's mutt-wizard (https://github.com/LukeSmithxyz/mutt-wizard) at
commit b4a28b2548e94c167bb74fcb5e8c44c34d2be842 (2026-07-26), GPLv3 (see
LICENSE), with the smallest patches that make it work here. No warranty.

- `originals/`: upstream's `bin/mw`, `bin/mailsync`, `lib/openfile` and the
  `share/` files that are patched, unchanged.
- `mw.patch`, `mailsync.patch`, `openfile.patch`, `share.patch`: Vertrice's
  changes (2026-12-16).
- `runtime/`: originals with the patches applied, and upstream's other
  `share/` files (`domains.csv`, `switch.muttrc`, `notmuch-temp`) unchanged.
  This is what runs: `vertrice-mail` runs `runtime/mw`,
  `vertrice-mail-sync` runs `runtime/mailsync`, `vertrice-mail-openfile`
  runs `runtime/openfile`.
- `SHA256`: every file above. `sh build -c` checks that originals and patches
  give runtime and that the hashes hold; `sh build` remakes runtime and
  SHA256 after a patch changes (its header says how to change one).

What the patches do:

- Passwords are in passage (age), in mail's own store
  (`~/.local/share/vertrice-mail-passage`, or `VERTRICE_MAIL_PASSAGE`), not
  pass (GnuPG). mbsync's `PassCmd` and msmtp's `passwordeval` name that store,
  so cron needs no environment.
- No password in an argument: the login check gives curl its configuration
  on standard input, and `-x` reads the password from standard input instead
  of taking it as an argument.
- `-O` adds an account that signs in with an OAuth token (Outlook): mbsync
  (`AuthMechs XOAUTH2`) and msmtp (`auth xoauth2`) read it with
  `pizauth show ADDRESS`, the login check gives it to curl on standard
  input, and there is no password. `vertrice-mail-add` runs the sign-in.
- `smtp_authenticators` is `login`, not `gssapi:login`: OpenBSD's neomutt
  package has no SASL, takes `gssapi` as an error and then reads none of
  `mutt-wizard.muttrc`. Sending goes through msmtp either way.
- Never plain IMAP: port 1143 is no longer `TLSType None`. curl checks the
  login against the same certificate file mbsync and msmtp get.
  `SSL_CERT_FILE` names a local bridge's own certificate (Proton), which
  msmtp then also pins by fingerprint.
- OpenBSD's grep and sed have no `\s`, `\S`, `\+`, `\?` or `\|`: those
  expressions are rewritten. No `PWR` signal, no setsid(1), no `pgrep -a`.
- `mw` runs under sh, not bash, and fills its templates with a small awk
  function, not gettext's envsubst.
- The share directory is the one beside `mw`; sync is `vertrice-mail-sync`
  (in the neomutt macros, the cron line of `-t`/`-T` and `mw -y`).
- mailsync searches no profile for variables and waits for no GnuPG key;
  it runs notmuch only when installed.
- No goimapnotify configuration is written (upstream's turns certificate
  checking off).
- Removing an account (`-D`) exits 0 and leaves the next msmtp account whole
  (each msmtp account ends with an empty line).

Needs neomutt, isync, msmtp, curl, age and the vendored passage
(`../../passage`, which runs on bash and gnugetopt), all in `pkglist`.
Outlook also needs pizauth and cyrus-sasl-xoauth2 (isync's XOAUTH2; msmtp's
is built in).

To take a newer upstream: copy its files over `originals/` (and the three
unpatched share files in `runtime/share/`), run `sh build`, and mend any
patch that no longer applies.
