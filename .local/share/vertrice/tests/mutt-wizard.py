#!/usr/bin/env python3
"""Vertrice's mutt-wizard (runtime/mw, mailsync, openfile) as shipped:
originals and patches reproduce it and its pins; mw writes the mbsync, msmtp
and neomutt configuration with the password in passage and in no argument;
real curl checks the login over verified TLS against a fake IMAP server;
the real isync, msmtp, neomutt, passage and age take what it writes, where
they are installed. Nothing reaches a real provider.
Usage: mutt-wizard.py [CLASS.test_name ...]"""
import base64
import hashlib
import os
from pathlib import Path
import re
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[4]
MW = REPO / '.local/share/openbsd/mail/mutt-wizard'
SH = shutil.which('oksh') or shutil.which('ksh') or 'sh'
SECRET = r'abcd "efgh\ijkl mnop'
LIST = '* LIST (\\HasNoChildren) "/" "INBOX"\r\n* LIST (\\HasNoChildren) "/" "Sent"\r\n'

# passage: entries are plain files in $PASSAGE_DIR; logs how it was called.
# The password goes from standard input to the file through no argument: this
# stand-in runs under the logging commands and ktrace like mw itself.
PASSAGE = r'''#!/bin/sh
echo "$* [$PASSAGE_DIR $PASSAGE_IDENTITIES_FILE]" >>"$STATE/passage"
for name; do :; done
case $1 in
insert) head -n 1 >"$PASSAGE_DIR/$name.age" ;;
show) cat "$PASSAGE_DIR/$name.age" ;;
rm) rm -f "$PASSAGE_DIR/$name.age" ;;
esac
'''
# curl: logs its arguments and the configuration on its standard input,
# answers with $STATE/list.
CURL = '#!/bin/sh\necho "$*" >"$STATE/curl-argv"\ncat >"$STATE/curl-config"\ncat "$STATE/list" 2>/dev/null\n'
MBSYNC = '#!/bin/sh\n[ "$1" = -v ] && { echo "isync 1.5.1"; exit; }\necho "$*" >>"$STATE/mbsync"\nexit $(cat "$STATE/mbsync-exit" 2>/dev/null || echo 0)\n'
# pizauth: logs its arguments; show prints the account's token.
PIZAUTH = '#!/bin/sh\necho "$*" >>"$STATE/pizauth"\n[ "$1" != show ] || echo TOKEN-fixture\n'
# Commands a password could pass through: each logs its arguments, then runs.
LOGGED = ('sed', 'printf', 'echo', 'cat', 'head', 'tr', 'grep', 'awk')


def real(name):
    return shutil.which(name, path='/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin')


class Fixture(unittest.TestCase):
    """A home with mail's passage store, and stand-ins before the real commands."""
    stand_ins = (('passage', PASSAGE), ('curl', CURL), ('mbsync', MBSYNC), ('neomutt', '#!/bin/sh\n'),
                 ('pizauth', PIZAUTH))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='mw-')
        t = Path(self.tmp.name).resolve()
        self.home, self.state, self.bin = t / 'home', t / 'state', t / 'bin'
        self.store = self.home / '.local/share/vertrice-mail-passage'
        for d in (self.store / 'store', self.state, self.bin):
            d.mkdir(parents=True)
        (self.store / 'store/.age-recipients').write_text('age1fixture\n')
        (self.store / 'identities').write_text('AGE-SECRET-KEY-FIXTURE\n')
        for name, body in self.stand_ins:
            (self.bin / name).write_text(body)
            (self.bin / name).chmod(0o755)
        for name in LOGGED:
            if real(name) and not (self.bin / name).exists():
                (self.bin / name).write_text(f'#!/bin/sh\necho "{name} $*" >>"$STATE/argv"\nexec {real(name)} "$@"\n')
                (self.bin / name).chmod(0o755)
        (self.state / 'list').write_bytes(LIST.encode())
        self.env = {'HOME': str(self.home), 'STATE': str(self.state), 'LC_ALL': 'C',
                    'PATH': f'{self.bin}:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin',
                    'MBSYNCRC': str(self.home / '.config/mbsync/config')}

    def tearDown(self):
        self.tmp.cleanup()

    def mw(self, *args, input='', env=None):
        return subprocess.run([SH, str(MW / 'runtime/mw'), *args], input=input, capture_output=True, text=True,
                              timeout=60, env={**self.env, **(env or {})})

    def add(self, addr, *args, secret=SECRET, env=None):
        return self.mw('-x', '-a', addr, '-i', 'imap.example.org', '-s', 'smtp.example.org', *args,
                       input=secret + '\n', env=env)

    def text(self, path):
        p = self.home / path
        return p.read_text() if p.exists() else ''

    def log(self, name):
        p = self.state / name
        return p.read_text() if p.exists() else ''


class Mw(Fixture, unittest.TestCase):
    def test_add_writes_tls_configuration_and_the_password_only_to_passage(self):
        p = self.add('a@example.org', '-S', '587', '-n', 'A Name')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('a@example.org (account #1) added successfully', p.stdout)
        self.assertEqual((self.store / 'store/a@example.org.age').read_text(), SECRET + '\n')
        env = f'PASSAGE_DIR={self.store}/store PASSAGE_IDENTITIES_FILE={self.store}/identities passage show a@example.org'
        sync = self.text('.config/mbsync/config')
        for line in ('Host imap.example.org', 'Port 993', 'TLSType IMAPS', 'CertificateFile ', f'PassCmd "{env}"',
                     'Far :a@example.org-remote:', 'Near :a@example.org-local:', 'Expunge Both'):
            self.assertIn(line, sync)
        send = self.text('.config/msmtp/config')
        for line in ('account a@example.org', 'host smtp.example.org', 'port 587', 'tls on', 'tls_trust_file',
                     f'passwordeval "{env}"', '# tls_starttls'):
            self.assertIn(line, send)
        account = self.text('.config/mutt/accounts/a@example.org.muttrc')
        self.assertIn('set sendmail = "msmtp -a a@example.org"', account)
        self.assertIn('mailboxes "=INBOX" "=Sent"', account)
        self.assertIn('vertrice-mail-sync a@example.org', account)
        muttrc = self.text('.config/mutt/muttrc')
        self.assertIn(f'source {MW}/runtime/share/mutt-wizard.muttrc', muttrc)
        self.assertIn(f'source {self.home}/.config/mutt/accounts/a@example.org.muttrc', muttrc)
        self.assertIn('macro index,pager i1 ', muttrc)
        self.assertTrue((self.home / '.local/share/mail/a@example.org/Sent/cur').is_dir())
        # The login check: verified TLS, the login on standard input.
        argv = self.log('curl-argv')
        self.assertIn('--url imaps://imap.example.org:993', argv)
        self.assertIn('--cacert /', argv)
        self.assertNotRegex(argv, r'(^| )(-k|--insecure)( |$)')
        self.assertEqual(self.log('curl-config'), 'user = "a@example.org:abcd \\"efgh\\\\ijkl mnop"\n')
        for where in (argv, self.log('argv'), self.log('passage'), p.stdout, p.stderr, sync, send, account, muttrc):
            self.assertNotIn('efgh', where, 'the password outside passage and curl\'s standard input')
        self.assertIn('sed ', self.log('argv'), 'the logged commands are the ones run')

    def test_second_account_then_removing_the_first_leaves_the_second_whole(self):
        for addr in ('a@example.org', 'b@example.org'):
            self.assertEqual(self.add(addr).returncode, 0)
        self.assertEqual(sorted(l.split()[1] for l in self.mw('-l').stdout.splitlines()), ['a@example.org', 'b@example.org'])
        self.assertIn('macro index,pager i2 ', self.text('.config/mutt/muttrc'))
        p = self.mw('-D', 'a@example.org')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        sync, send, muttrc = (self.text(f) for f in ('.config/mbsync/config', '.config/msmtp/config', '.config/mutt/muttrc'))
        for where in (sync, send, muttrc):
            self.assertNotIn('a@example.org', where)
        self.assertEqual(re.findall(r'^(?:IMAPStore|MaildirStore|Channel) .*$', sync, re.M),
                         ['IMAPStore b@example.org-remote', 'MaildirStore b@example.org-local', 'Channel b@example.org'])
        self.assertIn('# End profile', sync)
        self.assertRegex(send, r'(?s)account b@example.org\nhost smtp.example.org\n.*passwordeval .*tls on')
        self.assertIn('macro index,pager i2 ', muttrc)
        self.assertFalse((self.home / '.config/mutt/accounts/a@example.org.muttrc').exists())
        self.assertFalse((self.store / 'store/a@example.org.age').exists(), 'its password goes, as upstream')
        self.assertTrue((self.store / 'store/b@example.org.age').exists())
        self.assertTrue((self.home / '.local/share/mail/a@example.org/INBOX').is_dir(), 'mail stays without -X')
        self.assertEqual(self.mw('-l').stdout.split(), ['1', 'b@example.org'])

    def test_refused_login_writes_no_configuration(self):
        (self.state / 'list').write_text('')
        p = self.add('a@example.org')
        self.assertEqual(p.returncode, 1)
        self.assertIn('Log-on not successful', p.stdout)
        for f in ('.config/mbsync/config', '.config/msmtp/config', '.config/mutt/muttrc'):
            self.assertFalse((self.home / f).exists(), f)

    def test_saved_password_is_used_without_asking(self):
        (self.store / 'store/a@example.org.age').write_text('saved\n')
        p = self.mw('-a', 'a@example.org', '-i', 'imap.example.org', '-s', 'smtp.example.org')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn('insert', self.log('passage'))
        self.assertEqual(self.log('curl-config'), 'user = "a@example.org:saved"\n')

    def test_oauth_account_reads_its_token_from_pizauth(self):
        p = self.mw('-O', '-a', 'o@outlook.com', '-i', 'outlook.office365.com', '-s', 'smtp-mail.outlook.com', '-S', '587')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        sync, send = self.text('.config/mbsync/config'), self.text('.config/msmtp/config')
        for line in ('Host outlook.office365.com', 'AuthMechs XOAUTH2', 'PassCmd "pizauth show o@outlook.com"', 'TLSType IMAPS'):
            self.assertIn(line + '\n', sync)
        for line in ('host smtp-mail.outlook.com', 'auth xoauth2', 'passwordeval "pizauth show o@outlook.com"',
                     'tls on', '# tls_starttls'):
            self.assertIn(line + '\n', send)
        # The login check: the token as curl's configuration on standard input.
        self.assertEqual(self.log('curl-config'), 'user = "o@outlook.com:"\noauth2-bearer = "TOKEN-fixture"\n')
        self.assertIn('--cacert /', self.log('curl-argv'))
        for where in (self.log('curl-argv'), self.log('argv'), p.stdout, p.stderr, sync, send):
            self.assertNotIn('TOKEN', where, 'the token outside curl\'s standard input')
        self.assertEqual(self.log('passage'), '', 'no password is asked for or kept')
        self.assertEqual(self.mw('-D', 'o@outlook.com').returncode, 0)
        self.assertEqual(self.log('pizauth'), 'show o@outlook.com\nrevoke o@outlook.com\n')
        # A password account beside it keeps LOGIN and passage.
        self.assertEqual(self.add('a@example.org').returncode, 0)
        self.assertIn('AuthMechs LOGIN\n', self.text('.config/mbsync/config'))
        self.assertIn('auth on\n', self.text('.config/msmtp/config'))

    def test_no_passage_store_stops_before_asking(self):
        (self.store / 'store/.age-recipients').unlink()
        p = self.add('a@example.org')
        self.assertEqual(p.returncode, 1)
        self.assertIn('vertrice mail add', p.stdout)
        self.assertEqual(self.log('passage'), '')

    def test_no_port_gives_plain_imap(self):
        for port, tls in (('1143', 'IMAPS'), ('143', 'STARTTLS'), ('993', 'IMAPS')):
            addr = f'p{port}@example.org'
            self.assertEqual(self.add(addr, '-I', port).returncode, 0)
            block = self.text('.config/mbsync/config').split(f'IMAPStore {addr}-remote')[1]
            self.assertIn(f'Port {port}\n', block)
            self.assertIn(f'TLSType {tls}\n', block)
        self.assertNotIn('None', self.text('.config/mbsync/config'))

    def test_password_as_an_argument_is_not_taken(self):
        p = self.mw('-a', 'a@example.org', '-i', 'imap.example.org', '-s', 'smtp.example.org', '-x', 'in-argv', input='stdin\n')
        self.assertEqual((self.store / 'store/a@example.org.age').read_text(), 'stdin\n', p.stdout + p.stderr)

    @unittest.skipUnless(shutil.which('openssl'), 'needs openssl')
    def test_bridge_certificate_is_trusted_and_pinned(self):
        cert = self.state / 'bridge.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1', '-subj', '/CN=127.0.0.1',
                        '-keyout', str(self.state / 'key.pem'), '-out', str(cert)], check=True, capture_output=True)
        p = self.mw('-x', '-a', 'me@proton.me', '-i', 'localhost', '-I', '1143', '-s', 'localhost', '-S', '1025',
                    input='bridge\n', env={'SSL_CERT_FILE': str(cert)})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn(f'--cacert {cert}', self.log('curl-argv'))
        self.assertIn(f'CertificateFile {cert}\n', self.text('.config/mbsync/config'))
        self.assertIn('TLSType IMAPS', self.text('.config/mbsync/config'))
        self.assertRegex(self.text('.config/msmtp/config'),
                         rf'tls_trust_file\t{cert}\n(?s:.*)# tls_starttls\ntls_fingerprint ([0-9A-F]{{2}}:){{31}}[0-9A-F]{{2}}\n')

    @unittest.skipUnless(os.access('/usr/bin/ktrace', os.X_OK), 'needs OpenBSD ktrace')
    def test_password_in_no_argument_or_environment(self):
        # ktrace -i follows every command mw runs: x records each one's
        # arguments, X its environment.
        trace = self.state / 'ktrace.out'
        p = subprocess.run(['/usr/bin/ktrace', '-i', '-t', 'xX', '-f', str(trace), SH, str(MW / 'runtime/mw'),
                            '-x', '-a', 'a@example.org', '-i', 'imap.example.org', '-s', 'smtp.example.org'],
                           input=SECRET + '\n', capture_output=True, text=True, timeout=60, env=self.env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        dump = subprocess.run(['/usr/bin/kdump', '-t', 'xX', '-f', str(trace)],
                              capture_output=True, text=True, check=True).stdout.replace('\\\n\t', '')
        self.assertIn('curl', dump)
        self.assertNotIn('efgh', dump)
        # The same for a sign-in token; the stand-in pizauth is the one command that prints it.
        p = subprocess.run(['/usr/bin/ktrace', '-i', '-t', 'xX', '-f', str(trace), SH, str(MW / 'runtime/mw'),
                            '-O', '-a', 'o@outlook.com', '-i', 'imap.example.org', '-s', 'smtp.example.org'],
                           capture_output=True, text=True, timeout=60, env=self.env, stdin=subprocess.DEVNULL)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        dump = subprocess.run(['/usr/bin/kdump', '-t', 'xX', '-f', str(trace)],
                              capture_output=True, text=True, check=True).stdout.replace('\\\n\t', '')
        self.assertIn('pizauth', dump)
        self.assertNotIn('TOKEN', dump)


@unittest.skipUnless(real('curl') and shutil.which('openssl'), 'needs curl and openssl')
class Tls(Fixture, unittest.TestCase):
    """Real curl against a fake implicit-TLS IMAP server on loopback."""
    stand_ins = (('passage', PASSAGE), ('mbsync', MBSYNC), ('neomutt', '#!/bin/sh\n'), ('pizauth', PIZAUTH))
    caps = 'IMAP4rev1'

    def setUp(self):
        super().setUp()
        self.cert = self.state / 'cert.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1', '-subj', '/CN=localhost',
                        '-addext', 'subjectAltName=DNS:localhost',
                        '-keyout', str(self.state / 'key.pem'), '-out', str(self.cert)], check=True, capture_output=True)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(self.cert, self.state / 'key.pem')
        self.sock = socket.socket()
        self.sock.bind(('127.0.0.1', 0))
        self.sock.listen(4)
        self.port = str(self.sock.getsockname()[1])
        self.logins = []
        threading.Thread(target=self.serve, args=(ctx,), daemon=True).start()

    def tearDown(self):
        self.sock.close()
        super().tearDown()

    def serve(self, ctx):
        while True:
            try:
                raw, _ = self.sock.accept()
            except OSError:
                return
            try:
                with ctx.wrap_socket(raw, server_side=True) as c:
                    f = c.makefile('rwb')
                    f.write(b'* OK fixture\r\n'); f.flush()
                    for line in f:
                        tag, _, cmd = line.decode().strip().partition(' ')
                        verb = cmd.split(' ')[0].upper()
                        if verb == 'CAPABILITY':
                            f.write(f'* CAPABILITY {self.caps}\r\n'.encode())
                        elif verb == 'AUTHENTICATE':
                            self.logins.append(base64.b64decode(cmd.split(' ')[2]).decode())
                        elif verb == 'LOGIN':
                            self.logins.append(cmd)
                            if 'right' not in cmd:
                                f.write(f'{tag} NO refused\r\n'.encode()); f.flush()
                                continue
                        elif verb == 'LIST':
                            f.write(LIST.encode())
                        elif verb == 'LOGOUT':
                            f.write(b'* BYE fixture\r\n')
                        f.write(f'{tag} OK done\r\n'.encode()); f.flush()
                        if verb == 'LOGOUT':
                            break
                    # The file holds the socket open: close both, so a client
                    # that waits for the server's close (mbsync) sees it.
                    f.close()
            except (ssl.SSLError, OSError):
                pass

    def add_here(self, secret, env=None):
        return self.mw('-x', '-a', 'a@example.org', '-i', 'localhost', '-I', self.port, '-s', 'smtp.example.org',
                       input=secret + '\n', env=env)

    def test_trusted_certificate_right_password_adds_the_account(self):
        p = self.add_here('right one', env={'SSL_CERT_FILE': str(self.cert)})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(len(self.logins), 1)
        self.assertIn('right one', self.logins[0])
        self.assertIn('mailboxes "=INBOX" "=Sent"', self.text('.config/mutt/accounts/a@example.org.muttrc'))

    def test_trusted_certificate_wrong_password_adds_nothing(self):
        p = self.add_here('wrong one', env={'SSL_CERT_FILE': str(self.cert)})
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertEqual(len(self.logins), 1)
        self.assertFalse((self.home / '.config/mbsync/config').exists())

    def test_untrusted_certificate_never_gets_the_password(self):
        p = self.add_here('right one')
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertEqual(self.logins, [])
        self.assertFalse((self.home / '.config/mbsync/config').exists())


    def add_oauth_here(self):
        self.caps = 'IMAP4rev1 SASL-IR AUTH=XOAUTH2'
        return self.mw('-O', '-a', 'a@example.org', '-i', 'localhost', '-I', self.port, '-s', 'smtp.example.org',
                       env={'SSL_CERT_FILE': str(self.cert)})

    def test_oauth_token_is_the_xoauth2_login(self):
        p = self.add_oauth_here()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.logins, ['user=a@example.org\x01auth=Bearer TOKEN-fixture\x01\x01'])
        self.assertIn('mailboxes "=INBOX" "=Sent"', self.text('.config/mutt/accounts/a@example.org.muttrc'))

    def test_isync_signs_in_with_the_token(self):
        # The real mbsync with cyrus-sasl's XOAUTH2 plugin, as cron runs it.
        if not real('mbsync'):
            self.skipTest('needs mbsync')
        if not any(list(Path(d).glob('libxoauth2*')) for d in ('/usr/local/lib/sasl2', '/usr/lib/sasl2')):
            self.fail('cyrus-sasl-xoauth2 is not installed: run vertrice install again')
        self.assertEqual(self.add_oauth_here().returncode, 0)
        del self.logins[:]
        p = subprocess.run([real('mbsync'), '-c', self.env['MBSYNCRC'], '-l', 'a@example.org'], capture_output=True,
                           text=True, env=self.env, stdin=subprocess.DEVNULL, start_new_session=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.logins, ['user=a@example.org\x01auth=Bearer TOKEN-fixture\x01\x01'])
        self.assertIn('INBOX', p.stdout)


class Native(Fixture, unittest.TestCase):
    """What mw writes, read by the real programs."""
    def native(self, *names):
        for name in names:
            if not real(name):
                self.skipTest(f'needs {name}')
            if (self.bin / name).exists():
                (self.bin / name).unlink()

    def test_isync_reads_the_generated_configuration(self):
        self.native('mbsync')
        self.assertEqual(self.add('a@example.org').returncode, 0)
        p = subprocess.run(['mbsync', '-c', self.env['MBSYNCRC'], '--list-stores', 'a@example.org-local'],
                           capture_output=True, text=True, env=self.env, stdin=subprocess.DEVNULL, timeout=60)
        self.assertEqual((p.returncode, p.stderr), (0, ''), p.stdout)
        self.assertIn('INBOX', p.stdout)

    def test_msmtp_reads_the_generated_configuration(self):
        self.native('msmtp')
        self.assertEqual(self.add('a@example.org').returncode, 0)
        p = subprocess.run(['msmtp', f'--file={self.home}/.config/msmtp/config', '--account=a@example.org', '--pretend',
                            'someone@example.invalid'], capture_output=True, text=True, env=self.env,
                           stdin=subprocess.DEVNULL, timeout=60)
        self.assertEqual((p.returncode, p.stderr), (0, ''), p.stdout)
        self.assertRegex(p.stdout, r'tls\s+= on')

    def test_msmtp_reads_an_oauth_account(self):
        self.native('msmtp')
        version = subprocess.run(['msmtp', '--version'], capture_output=True, text=True, env=self.env).stdout
        self.assertIn('xoauth2', version.lower())
        self.assertEqual(self.mw('-O', '-a', 'o@outlook.com', '-i', 'imap.example.org', '-s', 'smtp.example.org').returncode, 0)
        p = subprocess.run(['msmtp', f'--file={self.home}/.config/msmtp/config', '--account=o@outlook.com', '--pretend',
                            'someone@example.invalid'], capture_output=True, text=True, env=self.env,
                           stdin=subprocess.DEVNULL, timeout=60)
        self.assertEqual((p.returncode, p.stderr), (0, ''), p.stdout)
        self.assertRegex(p.stdout, r'(?i)auth\s+= xoauth2')

    def test_neomutt_reads_the_generated_configuration(self):
        self.native('neomutt', 'mbsync')
        self.assertEqual(self.add('a@example.org').returncode, 0)
        p = subprocess.run(['neomutt', '-F', str(self.home / '.config/mutt/muttrc'), '-Q', 'sendmail', '-Q', 'folder'],
                           capture_output=True, text=True, env=self.env, stdin=subprocess.DEVNULL, timeout=60)
        self.assertEqual((p.returncode, p.stderr), (0, ''), p.stdout)
        self.assertIn('set sendmail = "msmtp -a a@example.org"', p.stdout)
        # neomutt prints the home directory as ~.
        self.assertIn(f'set folder = "{self.home}/.local/share/mail/a@example.org"', p.stdout.replace('"~/', f'"{self.home}/'))

    def test_passage_and_age_keep_the_password_the_generated_command_reads(self):
        for name in ('age', 'age-keygen', 'bash'):
            if not real(name):
                self.skipTest(f'needs {name}')
        shutil.rmtree(self.store)
        (self.store / 'store').mkdir(parents=True)
        subprocess.run(['age-keygen', '-o', str(self.store / 'identities')], check=True, capture_output=True)
        recipient = subprocess.run(['age-keygen', '-y', str(self.store / 'identities')], check=True, capture_output=True, text=True)
        (self.store / 'store/.age-recipients').write_text(recipient.stdout)
        (self.bin / 'passage').write_text(f'#!/bin/sh\nexec bash "{REPO}/.local/share/openbsd/passage/passage" "$@"\n')
        p = self.add('a@example.org')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn(b'efgh', (self.store / 'store/a@example.org.age').read_bytes())
        self.assertEqual(self.log('curl-config'), 'user = "a@example.org:abcd \\"efgh\\\\ijkl mnop"\n')
        command = re.search(r'^PassCmd "(.*)"$', self.text('.config/mbsync/config'), re.M).group(1)
        # As cron runs it: no terminal, no passage variables.
        shown = subprocess.run(['sh', '-c', command], capture_output=True, text=True, env=self.env,
                               stdin=subprocess.DEVNULL, start_new_session=True, timeout=60)
        self.assertEqual(shown.stdout, SECRET + '\n', shown.stderr)


class Runtime(Fixture, unittest.TestCase):
    def test_originals_and_patches_reproduce_the_pinned_runtime(self):
        pins = re.findall(r'^SHA256 \((.+)\) = ([0-9a-f]{64})$', (MW / 'SHA256').read_text(), re.M)
        shipped = {str(f.relative_to(MW)) for d in ('originals', 'runtime') for f in (MW / d).rglob('*') if f.is_file()}
        shipped |= {f.name for f in MW.glob('*.patch')} | {'LICENSE'}
        self.assertEqual({name for name, _ in pins}, shipped)
        for name, digest in pins:
            self.assertEqual(hashlib.sha256((MW / name).read_bytes()).hexdigest(), digest, name)
        if not shutil.which('patch'):
            self.skipTest('needs patch')
        p = subprocess.run([SH, str(MW / 'build'), '-c'], capture_output=True, text=True, timeout=60)
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, '', ''))

    def test_scripts_parse(self):
        for name in ('mw', 'mailsync', 'openfile', '../build'):
            subprocess.run([SH, '-n', str(MW / 'runtime' / name)], check=True)

    def sync(self, *args):
        (self.home / '.config/mutt').mkdir(parents=True, exist_ok=True)
        (self.home / '.config/mbsync').mkdir(parents=True, exist_ok=True)
        (self.home / '.config/mbsync/config').write_text('Channel a@example.org\n\nChannel b@example.org\n')
        (self.home / '.profile').write_text(f'export MBSYNCRC=$(touch {self.state}/profile-ran)\n')
        (self.bin / 'pgrep').write_text('#!/bin/sh\nexit 1\n')
        (self.bin / 'pgrep').chmod(0o755)
        return subprocess.run([SH, str(REPO / '.local/bin/openbsd/vertrice-mail-sync'), *args], capture_output=True,
                              text=True, timeout=60, env=self.env, stdin=subprocess.DEVNULL, start_new_session=True)

    def test_sync_runs_every_channel_or_the_named_one_without_a_terminal(self):
        p = self.sync()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        config = self.env['MBSYNCRC']
        self.assertEqual(sorted(self.log('mbsync').splitlines()),
                         [f'-c {config} -q a@example.org', f'-c {config} -q b@example.org'])
        self.assertFalse((self.state / 'profile-ran').exists(), 'no profile is evaluated')
        # pizauth is started for Outlook's tokens, once mail add has written its configuration.
        self.assertEqual(self.log('pizauth'), '')
        (self.home / '.config/pizauth.conf').write_text('')
        self.assertEqual(self.sync('a@example.org').returncode, 0)
        self.assertEqual(self.log('pizauth'), 'server\n')
        (self.state / 'mbsync').unlink()
        self.assertEqual(self.sync('b@example.org').returncode, 0)
        self.assertEqual(self.log('mbsync'), f'-c {config} -q b@example.org\n')
        p = self.sync('nobody@example.org')
        self.assertEqual(p.returncode, 1)
        self.assertIn('Account nobody@example.org not found', p.stdout)

    def test_sync_failure_is_reported(self):
        (self.state / 'mbsync-exit').write_text('1')
        self.assertEqual(self.sync().returncode, 1)

    def test_openfile_opens_a_copy(self):
        (self.bin / 'xdg-open').write_text('#!/bin/sh\necho "$1" >"$STATE/opened"\n')
        (self.bin / 'xdg-open').chmod(0o755)
        source = self.state / 'a file.pdf'
        source.write_text('attachment\n')
        p = subprocess.run([SH, str(REPO / '.local/bin/openbsd/vertrice-mail-openfile'), str(source)],
                           capture_output=True, text=True, timeout=60, env=self.env)
        self.assertEqual(p.returncode, 0, p.stderr)
        copy = self.home / '.cache/mutt-wizard/files/a file.pdf'
        self.assertEqual(copy.read_text(), 'attachment\n')
        for _ in range(50):
            if (self.state / 'opened').exists():
                break
            time.sleep(0.1)
        self.assertEqual(self.log('opened'), f'{copy}\n')


if __name__ == '__main__':
    unittest.main(verbosity=1)
