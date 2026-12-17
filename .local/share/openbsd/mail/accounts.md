# Adding mail accounts

`vertrice mail add you@example.com` does the work. What each provider needs
from you, once per account:

| Provider | What you do | Where |
|---|---|---|
| Google (gmail.com, or your own domain on Google) | Turn on 2-step sign-in, then make an app password; copy it | https://myaccount.google.com/apppasswords |
| iCloud (icloud.com, me.com, mac.com) | Make an app-specific password under Sign-In and Security; copy it | https://account.apple.com/account/manage |
| Yahoo | Generate an app password in Account security; copy it | https://login.yahoo.com/account/security |
| AOL | The same as Yahoo | https://login.aol.com/account/security |
| Fastmail | Make an app password for "Mail (IMAP/POP/SMTP)"; copy it | https://app.fastmail.com/settings/security/apps |
| mailbox.org | Nothing: it takes your account password | |
| Proton | Run Proton Bridge (here, or on the Mac with an ssh tunnel to ports 1143 and 1025); in Bridge set IMAP to SSL (SMTP stays STARTTLS), export its TLS certificate to `~/.local/state/vertrice/mail/proton-cert.pem`, copy the mailbox password Bridge shows | https://proton.me/mail/bridge |
| Outlook (outlook.com, hotmail.com, live.com, msn.com) | Turn IMAP on in Outlook's settings (Mail, Forwarding and IMAP), then sign in in the browser when `vertrice mail add` opens the page; see Outlook below | https://outlook.live.com/mail/0/options/mail/accounts |
| Tuta | Cannot work: it has no IMAP | |
| Anyone else | Usually your account password (or an app password if the provider asks for one); if no table knows its servers, it asks for them | |

Then, in the terminal: press Enter once you have copied the secret, and it is
read from the clipboard (which is cleared afterwards), or type `t` to type it
instead. A secret the server refuses sets nothing up: run the same command
again. A secret already in mail's passage store (see below) is used without
asking, so importing your passwords there first leaves only the address to
give.

The secret is kept in mail's own passage store (pass on age),
`~/.local/share/vertrice-mail-passage`: `store/` and its key, `identities`.
The first run makes the key, post-quantum when age can (`age-keygen -pq`,
age 1.3+), and says which it made. By the owner's choice the key has no
passphrase, so cron can download mail unattended; it guards mail only and
is never your main passage store. An existing store is used as it is.

## Outlook

Microsoft takes no password from a mail program, only a browser sign-in
(OAuth). `vertrice mail add you@outlook.com` writes the account into
`~/.config/pizauth.conf`, starts `pizauth server`, and shows a link (opening
it in the browser when X is running). Sign in there and allow the access;
the page then says pizauth has what it needs, and the setup goes on by
itself. It waits five minutes for you.

pizauth keeps the sign-in in memory and renews it; isync and msmtp ask it
with `pizauth show you@outlook.com`. Each change is saved encrypted to
mail's key, `~/.local/state/vertrice/mail/pizauth.age`, and read back when
pizauth starts (at login, or at cron's next download), so a reboot does
not ask you to sign in again. `pizauth status` shows each account;
`vertrice mail -D you@outlook.com` removes the account and its sign-in.

The program identity (client id) Microsoft sees is Thunderbird's public one,
on the `msclient=` line of `vertrice-mail-add`. To use your own Entra
registration instead, change that line, and the `client_id` line of each
account already in `pizauth.conf`, then `pizauth reload`.

First real sign-in checks, which no test here can make without Microsoft:

1. IMAP is switched on in Outlook's settings before you start (the link in
   the table); without it the sign-in works and the login check then fails.
2. The sign-in page accepts Thunderbird's client id for a personal account
   and returns to `http://localhost:PORT/` (pizauth listens there); a
   "redirect URI" or "unauthorized client" error means the own-registration
   swap above is needed now.
3. After signing in, `pizauth show you@outlook.com` prints a token, and the
   setup's login check then lists your folders (the handshake: XOAUTH2 to
   outlook.office365.com:993, and msmtp to smtp-mail.outlook.com:587 on the
   first message you send).
4. Token lifetime: about an hour later mail still syncs (pizauth renewed
   it), and after a reboot and login it syncs without a new sign-in (the
   saved sign-in was read back). `pizauth status` shows both.

`vertrice mail status` lists each account, how much mail it has and when it
last downloaded. Every folder syncs both ways, as mutt-wizard does: what you
delete in neomutt goes from the server too. neomutt sends through msmtp
(`~/.config/msmtp/config`), which reads the same secret from passage.

`vertrice mail -h` lists the rest (mutt-wizard's `mw`): `-l` lists accounts,
`-D you@example.com` removes one and its secret (messages stay; `-X` removes
them too), `-r` reorders them (the first is the default).

The provider table is `providers` here: one line per provider that needs its
own step. Others are found automatically.
