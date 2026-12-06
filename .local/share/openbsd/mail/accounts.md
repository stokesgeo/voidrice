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
| Outlook (outlook.com, hotmail.com, live.com) | Not yet: Microsoft allows only a browser sign-in. `vertrice mail add` prepares `pizauth` (packages pizauth and cyrus-sasl-xoauth2) for it | |
| Tuta | Cannot work: it has no IMAP | |
| Anyone else | Usually your account password (or an app password if the provider asks for one); if no table knows its servers, it asks for them | |

Then, in the terminal: press Enter once you have copied the secret, and it is
read from the clipboard (which is cleared afterwards), or type `t` to type it
instead. A wrong secret is reported before anything is written. If anything
stops it, run the same command again: it picks up where it stopped.

The secret is kept in mail's own passage store (pass on age),
`~/.local/share/vertrice-mail-passage`: `store/` and its key, `identities`.
The first run makes the key, post-quantum when age can (`age-keygen -pq`,
age 1.3+), and says which it made. By the owner's choice the key has no
passphrase, so cron can download mail unattended; it guards mail only and
is never your main passage store. An existing store is used as it is.

An account set up before passage kept its secret in `~/.password-store`,
which mail no longer reads. Nothing moves it for you: run
`vertrice mail -D you@example.com` (messages stay), then
`vertrice mail add you@example.com`, then delete the old entry with
`pass rm you@example.com` when downloads work.

`vertrice mail status` lists each account, how much mail it has and when it
last downloaded. Every folder syncs both ways, as mutt-wizard does: what you
delete in neomutt goes from the server too. neomutt sends through msmtp
(`~/.config/msmtp/config`), which reads the same secret from passage.

Accounts set up before sending: `vertrice update` switches them over once,
with nothing to retype. Their mail so far stays in
`~/.local/share/mail-one-way/ADDRESS` (two-way sync would otherwise delete on
the server what you deleted here); the next sync downloads every folder
afresh. Remove that copy when you no longer want it.

The provider table is `providers` here: one line per provider that needs its
own step. Others are found automatically.
