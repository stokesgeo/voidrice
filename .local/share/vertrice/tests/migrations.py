#!/usr/bin/env python3
"""The one-shot migrations (.local/share/openbsd/migrations): the runner runs
each step once and records it, retries a failed one, and stops on a retired
path without moving it; the Pi and agent-home steps move the old layouts and
say what they cannot. Everything happens in a throwaway HOME."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

MIGRATIONS = Path(__file__).resolve().parents[4] / '.local/share/openbsd/migrations'


class Migrations(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix='migrations-test-')
        self.home = Path(self.scratch.name)
        self.env = {'HOME': str(self.home), 'PATH': '/bin:/usr/bin', 'XDG_CONFIG_HOME': str(self.home / '.config'),
                    'XDG_DATA_HOME': str(self.home / '.local/share'), 'XDG_STATE_HOME': str(self.home / '.local/state'),
                    'XDG_CACHE_HOME': str(self.home / '.cache')}
        self.state = self.home / '.local/state/vertrice/migrations'
        self.notice = self.home / '.local/state/vertrice/notices/migrate'

    def tearDown(self):
        self.scratch.cleanup()

    def run_in(self, steps):
        return subprocess.run([str(steps / 'run')], env=self.env, capture_output=True, text=True)

    def own_steps(self, steps, retired=''):
        """A migrations directory with the real runner and lib and the given steps."""
        d = self.home / 'm'
        d.mkdir()
        for name in ('run', 'lib'):
            shutil.copy(MIGRATIONS / name, d / name)
        (d / 'retired').write_text(retired)
        for name, body in steps.items():
            (d / name).write_text('#!/bin/sh\n' + body)
            (d / name).chmod(0o755)
        return d

    def test_fresh_machine_runs_every_step_and_changes_nothing(self):
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 0, r.stderr)
        steps = sorted(p.name for p in MIGRATIONS.iterdir() if p.name[:4].isdigit())
        self.assertEqual(self.state.read_text().split(), steps)
        self.assertFalse((self.home / '.config').exists(), 'created something on a fresh machine')

    def test_runs_once_in_name_order(self):
        log = self.home / 'log'
        d = self.own_steps({'2000-01-02-b': f'echo b >>{log}\n', '2000-01-01-a': f'echo a >>{log}\n'})
        self.assertEqual(self.run_in(d).returncode, 0)
        self.assertEqual(self.run_in(d).returncode, 0)
        self.assertEqual(log.read_text(), 'a\nb\n')

    def test_failed_step_stops_and_runs_again(self):
        flag = self.home / 'fail'
        flag.touch()
        log = self.home / 'log'
        d = self.own_steps({'2000-01-01-a': f'[ ! -e {flag} ] || exit 1\necho a >>{log}\n',
                            '2000-01-02-b': f'echo b >>{log}\n'})
        r = self.run_in(d)
        self.assertEqual(r.returncode, 1)
        self.assertIn('2000-01-01-a failed', r.stderr)
        self.assertIn('2000-01-01-a failed', self.notice.read_text())
        self.assertFalse(log.exists(), 'ran on past a failed step')
        flag.unlink()
        self.assertEqual(self.run_in(d).returncode, 0)
        self.assertEqual(log.read_text(), 'a\nb\n')
        self.assertFalse(self.notice.exists())

    def test_retired_path_breaks_loudly(self):
        (self.home / '.old/x').mkdir(parents=True)
        d = self.own_steps({'2000-01-01-a': 'exit 0\n'}, retired='# note\n~/.old\t~/.config/new\n')
        r = self.run_in(d)
        self.assertEqual(r.returncode, 1)
        line = '~/.old is retired; your files belong in ~/.config/new; move them and run vertrice update again'
        self.assertEqual(r.stderr.strip(), line)
        self.assertEqual(self.notice.read_text().strip(), line)
        self.assertTrue((self.home / '.old/x').is_dir(), 'moved a retired path')
        self.assertFalse(self.state.exists() and self.state.read_text(), 'ran steps past a retired path')

    def test_pi_first_layout_moves(self):
        app = self.home / '.local/share/vertrice-pi'
        for d in ('profile', 'state/sessions/a', 'build-inputs/ro', 'preparations'):
            (app / d).mkdir(parents=True)
        (app / 'profile/auth.json').write_text('{"sign": "in"}')
        (app / 'profile/settings.json').write_text('{"theme": "old"}')
        (app / 'profile/AGENTS.md').write_text('copy')
        (app / 'state/sessions/a/s.jsonl').write_text('session')
        (app / 'build-inputs/ro').chmod(0o500)
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.home / '.config/pi/auth.json').read_text(), '{"sign": "in"}')
        self.assertEqual((self.home / '.config/pi/settings.json').read_text(), '{"theme": "old"}')
        self.assertEqual((self.home / '.local/share/pi/sessions/a/s.jsonl').read_text(), 'session')
        for gone in ('profile', 'state', 'build-inputs', 'preparations'):
            self.assertFalse((app / gone).exists(), gone)

    def test_pi_dot_pi_moves_and_goes(self):
        old = self.home / '.pi/agent'
        (old / 'sessions/b').mkdir(parents=True)
        (old / 'auth.json').write_text('{"a": 1}')
        (old / 'models.json').write_text('{}')
        (old / 'sessions/b/s.jsonl').write_text('s')
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.home / '.config/pi/auth.json').read_text(), '{"a": 1}')
        self.assertTrue((self.home / '.config/pi/models.json').exists())
        self.assertEqual((self.home / '.local/share/pi/sessions/b/s.jsonl').read_text(), 's')
        self.assertFalse((self.home / '.pi').exists(), '~/.pi left behind')

    def test_pi_leftover_is_named_and_retried(self):
        old = self.home / '.pi/agent'
        old.mkdir(parents=True)
        (old / 'auth.json').write_text('{}')
        (old / 'mystery').write_text('?')
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 1)
        self.assertIn('still holds: mystery', r.stderr)
        self.assertTrue((self.home / '.config/pi/auth.json').exists(), 'the known files still moved')
        (old / 'mystery').unlink()
        self.assertEqual(self.run_in(MIGRATIONS).returncode, 0)
        self.assertFalse((self.home / '.pi').exists())

    def test_both_places_is_the_owners_call(self):
        (self.home / '.pi/agent').mkdir(parents=True)
        (self.home / '.pi/agent/auth.json').write_text('old')
        (self.home / '.config/pi').mkdir(parents=True)
        (self.home / '.config/pi/auth.json').write_text('new')
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 1)
        self.assertIn('both', r.stderr)
        self.assertEqual((self.home / '.config/pi/auth.json').read_text(), 'new', 'overwrote the new place')
        self.assertEqual((self.home / '.pi/agent/auth.json').read_text(), 'old', 'removed the old one')

    def test_agent_home_moves_records_and_state(self):
        old = self.home / '.agents'
        for d in ('streams/s', 'decisions', 'daybook', 'loops', 'reports', 'memory', 'archive',
                  'tasks', 'plans', 'handoffs', 'sessions/opencode', 'skills/naming'):
            (old / d).mkdir(parents=True)
        (old / 'streams/s/brief.md').write_text('brief')
        (old / 'archive/a.md').write_text('a')
        (old / 'tasks/t.md').write_text('task')
        (old / 'USER.md').write_text('me')
        (old / '.gitignore').write_text('*')
        (old / 'skills/README.md').write_text('seed')
        (old / 'sessions/opencode/s.json').write_text('s')
        (self.home / '.local/share/vertrice-work/tasks').mkdir(parents=True)
        (self.home / '.local/share/vertrice-work/tasks/w.md').write_text('w')
        for name in ('AGENTS.md', 'VALUES.md', 'skills/naming/SKILL.md'):
            (old / name).write_text(name)
        viceroy = self.home / '.local/state/vertrice'
        viceroy.mkdir(parents=True)
        (viceroy / 'viceroy.md').write_text('log')
        (viceroy / 'viceroy-clashes.md').write_text('clashes')
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 0, r.stderr)
        data = self.home / '.local/share/agents'
        self.assertEqual((data / 'streams/s/brief.md').read_text(), 'brief')
        self.assertEqual((data / 'archive/a.md').read_text(), 'a')
        for d in ('decisions', 'daybook', 'loops', 'reports', 'memory'):
            self.assertTrue((data / d).is_dir(), d)
        store = data / 'archive/old-store'
        self.assertEqual((store / 'tasks/t.md').read_text(), 'task')
        self.assertEqual((store / 'USER.md').read_text(), 'me')
        self.assertEqual((store / '.gitignore').read_text(), '*')
        self.assertEqual((store / 'skills-README.md').read_text(), 'seed')
        self.assertEqual((store / 'vertrice-work/tasks/w.md').read_text(), 'w')
        self.assertFalse((self.home / '.local/share/vertrice-work').exists())
        self.assertTrue((store / 'plans').is_dir() and (store / 'handoffs').is_dir())
        self.assertEqual((store / 'sessions/opencode/s.json').read_text(), 's')
        self.assertEqual((data / 'viceroy/viceroy.md').read_text(), 'log')
        self.assertEqual((data / 'viceroy/viceroy-clashes.md').read_text(), 'clashes')
        self.assertEqual(sorted(p.name for p in old.iterdir()), ['AGENTS.md', 'VALUES.md', 'skills'])
        self.assertEqual(sorted(p.name for p in (old / 'skills').iterdir()), ['naming'])
        self.assertEqual(data.stat().st_mode & 0o777, 0o700)

    def test_agent_home_never_overwrites(self):
        (self.home / '.agents/streams').mkdir(parents=True)
        (self.home / '.agents/streams/old.md').write_text('old')
        (self.home / '.local/share/agents/streams').mkdir(parents=True)
        (self.home / '.local/share/agents/streams/new.md').write_text('new')
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 1)
        self.assertIn(f'both {self.home}/.agents/streams and {self.home}/.local/share/agents/streams exist', r.stderr)
        self.assertEqual((self.home / '.agents/streams/old.md').read_text(), 'old')
        self.assertEqual((self.home / '.local/share/agents/streams/new.md').read_text(), 'new')
        self.assertNotIn('2026-11-30-agent-home', self.state.read_text())

    # What the one-way mail setup (before sending) wrote for an account, as
    # its mutt-wizard did: the mbsync block, the review-only draft, the
    # account's muttrc. {h} is HOME, {a} the address, {imap} its server.
    OLD_SYNC = '''
# mw account begin {a}

IMAPStore {a}-remote
Host {imap}
Port {port}
User {a}
PassCmd "/bin/ksh -c 'set +axv; unset value first; value=$(PASSAGE_DIR=\\"$1\\" PASSAGE_IDENTITIES_FILE=\\"$2\\" passage show \\"$3\\") || {{ unset value; exit 1; }}; first=$(print -r -- \\"$value\\" | {{ IFS= read -r first; print -rn -- \\"$first\\"; }}); unset value; [ -n \\"$first\\" ] || {{ unset first; exit 1; }}; print -rn -- \\"$first\\"; unset first' mw '{h}/.local/share/vertrice-mail-passage/store' '{h}/.local/share/vertrice-mail-passage/identities' '{a}'"
AuthMechs LOGIN
SSLType IMAPS
CertificateFile "{cert}"

MaildirStore {a}-local
Subfolders Verbatim
Path "{h}/.local/share/mail/{a}/"
Inbox "{h}/.local/share/mail/{a}/INBOX"

Channel {a}
Expunge None
Far :{a}-remote:
Near :{a}-local:
Patterns INBOX
Sync Pull New
Create Near
Remove None
SyncState *
MaxMessages 0
ExpireUnread no
# End profile

# mw account end {a}
'''
    OLD_DRAFT = '''
# mw account begin {a}
# SMTP DISABLED: review-only draft, not an active msmtp config.
account {a}
host smtp.invalid
port 465
tls on
tls_starttls off
auth off
from {a}
# mw account end {a}
'''
    OLD_ACCOUNT = '''# vim: filetype=neomuttrc
# muttrc file for account {a}
set realname = "{n}"
set from = "{a}"
unset smtp_url smtp_pass smtp_oauth_refresh_command
set sendmail = "/usr/bin/false"
alias me "{n}" <{a}>
set folder = "{h}/.local/share/mail/{a}"
set header_cache = "{h}/.cache/mutt-wizard/{a}/headers"
set message_cachedir = "{h}/.cache/mutt-wizard/{a}/bodies"
set mbox_type = Maildir
set hostname = "{d}"
set spoolfile = "+INBOX"
set postponed = +Drafts
set trash = +Trash
set record = +Sent
# No WKS/direct-msmtp or automatic sync macros in this review delta.

set mailcap_sanitize = yes
set mailcap_path = "{h}/.config/mutt/mailcap"
bind index j next-entry
bind index k previous-entry
bind index,pager S sync-mailbox
bind attach <Enter> view-mailcap
auto_view text/html
alternative_order text/plain text/html
macro index,pager O "<shell-escape>vertrice-mail -Y<enter>" "Download new mail; S saves locally"
set status_format = "LOCAL ONLY - S saves locally; O downloads; SENDING DISABLED | %f %m msgs"
set compose_format = "SENDING DISABLED - P postpones | %a attachments"
macro compose y "<enter-command>echo 'Sending disabled; body/attachments retained. P postpones draft.'<enter>" "sending disabled; keep draft"
mailboxes "{h}/.local/share/mail/{a}/INBOX"
# Local INBOX selected by spoolfile; no folder creation from LIST.
'''

    def one_way_mail(self, accounts):
        """The one-way setup's files for ACCOUNTS: (address, imap, port, cert)."""
        h = self.home
        cfg = h / '.config'
        (cfg / 'mutt/accounts').mkdir(parents=True)
        (cfg / 'mbsync').mkdir()
        reader = '# mw shared selector prefix\nbind index,pager i noop\n'
        sync = draft = ''
        for i, (a, imap, port, cert) in enumerate(accounts, 1):
            f = dict(h=h, a=a, imap=imap, port=port, cert=cert, n=a.split('@')[0], d=a.split('@')[1])
            sync += self.OLD_SYNC.format(**f)
            draft += self.OLD_DRAFT.format(**f)
            (cfg / f'mutt/accounts/{a}.muttrc').write_text(self.OLD_ACCOUNT.format(**f))
            reader += f'\n# mw account begin {a}\n' + (f'source "{cfg}/mutt/accounts/{a}.muttrc"\n' if i == 1 else '')
            for key in ('Enter', 'Return'):
                reader += (f'macro index,pager i{i}<{key}> "<sync-mailbox><enter-command>source \\"{cfg}/mutt/accounts/{a}.muttrc\\"'
                           f'<enter><change-folder>!<enter>;<check-stats>" "switch to {a}"\n')
            reader += f'# mw account end {a}\n'
            inbox = h / '.local/share/mail' / a / 'INBOX'
            for leaf in ('cur', 'new', 'tmp'):
                (inbox / leaf).mkdir(parents=True)
            (inbox / 'cur/1:2,S').write_text(f'Subject: kept for {a}\n\nbody\n')
        (cfg / 'mutt/muttrc').write_text(reader)
        (cfg / 'mbsync/config').write_text(sync)
        (cfg / 'mutt/smtp-draft.txt').write_text(draft)
        state = h / '.local/state/vertrice/mail'
        state.mkdir(parents=True)
        return state

    def test_mail_one_way_accounts_send_and_sync_every_folder(self):
        h = self.home
        cert = h / 'bridge.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1', '-subj', '/CN=127.0.0.1',
                        '-keyout', str(h / 'bridge.key'), '-out', str(cert)], check=True, capture_output=True)
        pin = subprocess.run(['openssl', 'x509', '-noout', '-fingerprint', '-sha256', '-in', str(cert)],
                             check=True, capture_output=True, text=True).stdout.strip().split('=', 1)[1]
        state = self.one_way_mail([('a@example.org', 'imap.gmail.com', 993, '/etc/ssl/cert.pem'),
                                   ('p@proton.me', 'localhost', 1143, str(cert)),
                                   ('c@126.com', 'imap.126.com', 993, '/etc/ssl/cert.pem')])
        (state / 'a@example.org').write_text('google\n')  # own domain on Google
        (state / 'p@proton.me').write_text('proton\n')
        foreign = '# the owner\'s own msmtp account\naccount own\nhost own.example\n'
        (h / '.config/msmtp').mkdir()
        (h / '.config/msmtp/config').write_text(foreign)
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 0, r.stderr)
        cfg = h / '.config'
        self.assertFalse((cfg / 'mutt/smtp-draft.txt').exists())
        msmtp = (cfg / 'msmtp/config').read_text()
        self.assertTrue(msmtp.startswith(foreign))
        # As Vertrice's mutt-wizard writes it: the passage entry PassCmd names.
        passcmd = ('/bin/ksh -c \'set -o pipefail; PASSAGE_DIR="$1" PASSAGE_IDENTITIES_FILE="$2" passage show "$3" | '
                   '{{ IFS= read -r l && [ -n "$l" ] && print -rn -- "$l"; }}\' mw '
                   "'{h}/.local/share/vertrice-mail-passage/store' '{h}/.local/share/vertrice-mail-passage/identities' '{a}'")
        for a, host, port, tls in [('a@example.org', 'smtp.gmail.com', '465', 'tls_starttls off\n'),
                                   ('p@proton.me', 'localhost', '1025', f'tls_starttls on\ntls_fingerprint {pin}\n'),
                                   ('c@126.com', 'smtp.126.com', '587', 'tls_starttls on\n')]:
            trust = cert if a == 'p@proton.me' else '/etc/ssl/cert.pem'
            block = (f'\n# mw account begin {a}\naccount {a}\nhost {host}\nport {port}\nfrom {a}\nuser {a}\n'
                     f'passwordeval "{passcmd.format(h=h, a=a)}"\nauth on\ntls on\ntls_trust_file "{trust}"\n'
                     f'logfile "{cfg}/msmtp/msmtp.log"\n{tls}\n# mw account end {a}\n')
            self.assertIn(block, msmtp)
            account = (cfg / f'mutt/accounts/{a}.muttrc').read_text()
            self.assertIn(f'set sendmail = "msmtp -a {a}"\n', account)
            self.assertIn('macro index,pager O "<shell-escape>vertrice-mail -Y<enter>" "Sync mail"\n', account)
            for gone in ('/usr/bin/false', 'SENDING DISABLED', 'LOCAL ONLY', 'macro compose', 'Local INBOX'):
                self.assertNotIn(gone, account)
            # The one-way download is kept whole; an empty INBOX waits for the first sync.
            kept = h / '.local/share/mail-one-way' / a / 'INBOX/cur/1:2,S'
            self.assertEqual(kept.read_text(), f'Subject: kept for {a}\n\nbody\n')
            inbox = h / '.local/share/mail' / a / 'INBOX'
            self.assertEqual([sorted(p.name for p in inbox.iterdir()), list((inbox / 'cur').iterdir())], [['cur', 'new', 'tmp'], []])
        sync = (cfg / 'mbsync/config').read_text()
        self.assertEqual(sync.count('Patterns * !"[Gmail]/All Mail"\nCreate Both\n'), 3)
        self.assertEqual(sync.count('Expunge Both\n'), 3)
        for gone in ('Sync Pull New', 'Create Near', 'Remove None', 'Patterns INBOX', 'Expunge None'):
            self.assertNotIn(gone, sync)
        self.assertIn('2026-12-05-mail-sending', self.state.read_text())
        # Vertrice's own mutt-wizard takes the result as its own: it removes
        # an account through its whole check (needs neomutt, isync, msmtp).
        if all(os.access(f'/usr/local/bin/{c}', os.X_OK) for c in ('neomutt', 'mbsync', 'msmtp')):
            (h / '.local/share/vertrice-mail-passage/store').mkdir(parents=True)
            mw = MIGRATIONS.parent / 'mail/mutt-wizard/runtime/mw'
            p = subprocess.run(['/bin/ksh', str(mw), '--password-stdin', '-D', 'c@126.com'], input='',
                               env=dict(self.env, PATH='/bin:/usr/bin:/usr/local/bin', MBSYNCRC=str(cfg / 'mbsync/config')),
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertNotIn('c@126.com', (cfg / 'msmtp/config').read_text())

    def test_mail_unknown_sending_server_stops_and_says_where(self):
        state = self.one_way_mail([('x@nowhere.invalid', 'imap.nowhere.invalid', 993, '/etc/ssl/cert.pem')])
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 1)
        self.assertIn(f'no sending server known for x@nowhere.invalid: write it as host:port to {state}/x@nowhere.invalid.smtp', r.stderr)
        self.assertTrue((self.home / '.config/mutt/smtp-draft.txt').exists(), 'finished without a server')
        (state / 'x@nowhere.invalid.smtp').write_text('mail.nowhere.invalid:465\n')
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('host mail.nowhere.invalid\nport 465\n', (self.home / '.config/msmtp/config').read_text())

    def test_mail_unfinished_setup_stops(self):
        self.one_way_mail([('a@example.org', 'imap.gmail.com', 993, '/etc/ssl/cert.pem')])
        (self.home / '.config/mutt/.mw-pending').mkdir()
        r = self.run_in(MIGRATIONS)
        self.assertEqual(r.returncode, 1)
        self.assertIn('unfinished', r.stderr)
        self.assertTrue((self.home / '.local/share/mail/a@example.org/INBOX/cur/1:2,S').exists())


if __name__ == '__main__':
    unittest.main()
