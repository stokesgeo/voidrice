#!/usr/bin/env python3
"""vertrice mail add and check, with stand-ins for vertrice-mail (the fork,
tested on its own), xclip, dig and curl, and one real check: a fake TLS SMTP
server that real curl signs in to. Nothing reaches a real provider.
Usage: mail-add.py REPO [SHELL]"""
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest

REPO = Path(sys.argv[1]).resolve()
SH = sys.argv[2] if len(sys.argv) > 2 else (shutil.which('oksh') or shutil.which('ksh') or 'sh')
del sys.argv[1:]
SECRET = 'abcd efgh ijkl mnop'

# The fork: records its arguments and stdin; -l lists $STATE/accounts.
FORK = r'''#!/bin/sh
if [ "$1" = -l ]; then [ -s "$STATE/accounts" ] && nl "$STATE/accounts"; exit; fi
printf '%s\n' "$*" >"$STATE/fork-args"
cat >"$STATE/fork-stdin"
exit $(cat "$STATE/fork-exit" 2>/dev/null || echo 0)
'''
XCLIP = r'''#!/bin/sh
case "$*" in *-o*) cat "$STATE/clipboard" 2>/dev/null ;; *) cat >/dev/null; echo cleared >>"$STATE/xclip" ;; esac
'''
DIG = '#!/bin/sh\ncat "$STATE/mx" 2>/dev/null\n'
# curl: autoconfig fetches print $STATE/autoconfig; SMTP checks (config on
# stdin) exit with $STATE/smtp-exit.
CURL = r'''#!/bin/sh
case "$*" in *autoconfig*) cat "$STATE/autoconfig" 2>/dev/null || exit 22; exit ;; esac
cat >"$STATE/curl-config"
exit $(cat "$STATE/smtp-exit" 2>/dev/null || echo 0)
'''


def prerequisites(bin, home):
    """The commands vertrice mail add checks for, as stand-ins, and a pass store."""
    for name in ('mbsync', 'neomutt', 'pass', 'gpg'):
        (bin / name).write_text('#!/bin/sh\nexit 1\n')
        (bin / name).chmod(0o755)
    if not (bin / 'python3').exists():  # OpenBSD's is in /usr/local/bin
        (bin / 'python3').symlink_to(sys.executable)
    (home / '.password-store').mkdir(parents=True)
    (home / '.password-store/.gpg-id').write_text('KEYID\n')


def install(home):
    """The scripts as a checkout holds them: they find the provider table
    beside themselves (../../share), whatever XDG_DATA_HOME says."""
    for f in (REPO / '.local/bin/openbsd').glob('vertrice-mail-*'):
        shutil.copy(f, home / '.local/bin/openbsd' / f.name)


class MailAdd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='mail-add-')
        t = Path(self.tmp.name)
        self.home, self.state, self.bin = t / 'home', t / 'state', t / 'bin'
        for d in (self.home / '.local/share/openbsd/mail', self.home / '.local/bin/openbsd', self.state, self.bin):
            d.mkdir(parents=True)
        shutil.copy(REPO / '.local/share/openbsd/mail/providers', self.home / '.local/share/openbsd/mail/providers')
        install(self.home)
        for name, body in (('vertrice-mail', FORK), ('xclip', XCLIP), ('dig', DIG), ('curl', CURL)):
            (self.bin / name).write_text(body)
            (self.bin / name).chmod(0o755)
        prerequisites(self.bin, self.home)
        (self.state / 'clipboard').write_text(SECRET + '\n')
        self.env = {'HOME': str(self.home), 'PATH': f'{self.bin}:/usr/bin:/bin', 'STATE': str(self.state),
                    'DISPLAY': ':0', 'LC_ALL': 'C'}

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, addr, answers='\n', script='vertrice-mail-add', env=None):
        return subprocess.run([SH, str(self.home / '.local/bin/openbsd' / script), *([addr] if addr else [])],
                              input=answers, capture_output=True, text=True, timeout=30, env={**self.env, **(env or {})})

    def read(self, name):
        p = self.state / name
        return p.read_text() if p.exists() else None

    def test_google(self):
        p = self.add('Someone@Gmail.com')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('https://myaccount.google.com/apppasswords', p.stdout)
        self.assertEqual(self.read('fork-args').split(), ['--password-stdin', '-a', 'someone@gmail.com', '-i', 'imap.gmail.com', '-I', '993'])
        self.assertEqual(self.read('fork-stdin'), f'yes\n{SECRET}\nlater\n')
        self.assertNotIn(SECRET, self.read('fork-args'))
        self.assertIn('url = "smtps://smtp.gmail.com:465"', self.read('curl-config'))
        self.assertEqual(self.read('xclip'), 'cleared\n', 'clipboard cleared after reading')
        self.assertEqual((self.home / '.local/state/vertrice/mail/someone@gmail.com').read_text(), 'google\n')
        self.assertIn('Mail works for someone@gmail.com', p.stdout)
        self.assertNotIn(SECRET, p.stdout + p.stderr)

    def test_icloud_starttls(self):
        p = self.add('me@icloud.com')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('url = "smtp://smtp.mail.me.com:587"', self.read('curl-config'))
        self.assertIn('ssl-reqd', self.read('curl-config'))

    def test_wrong_secret_stops_before_anything_is_written(self):
        (self.state / 'smtp-exit').write_text('67')
        p = self.add('someone@fastmail.com')
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('refused that secret', p.stderr)
        self.assertIsNone(self.read('fork-args'), 'the fork was not run')

    def test_unreachable_smtp_goes_on(self):
        (self.state / 'smtp-exit').write_text('7')
        p = self.add('someone@yahoo.com')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('Could not reach', p.stdout)

    def test_missing_command_stops_before_asking(self):
        if shutil.which('mbsync', path='/usr/bin:/bin'):
            self.skipTest('mbsync installed on this machine')
        (self.bin / 'mbsync').unlink()
        p = self.add('someone@gmail.com')
        self.assertEqual(p.returncode, 1)
        self.assertIn('install these first: mbsync', p.stderr)
        self.assertNotIn('Copy it', p.stdout)
        self.assertIsNone(self.read('fork-args'))

    def test_no_pass_store_stops_before_asking(self):
        (self.home / '.password-store/.gpg-id').unlink()
        p = self.add('someone@gmail.com')
        self.assertEqual(p.returncode, 1)
        self.assertIn('needs a pass store', p.stderr)
        self.assertIn('pass init KEYID', p.stderr)
        self.assertNotIn('Copy it', p.stdout)
        self.assertIsNone(self.read('fork-args'))

    def test_pass_store_from_environment(self):
        (self.home / '.password-store/.gpg-id').unlink()
        store = self.state / 'store'
        store.mkdir()
        (store / '.gpg-id').write_text('KEYID\n')
        p = self.add('someone@gmail.com', env={'PASSWORD_STORE_DIR': str(store)})
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_tuta_refused(self):
        p = self.add('me@tuta.com')
        self.assertEqual(p.returncode, 3)
        self.assertIn('no IMAP', p.stderr)
        self.assertIsNone(self.read('fork-args'))

    def test_already_set_up(self):
        (self.state / 'accounts').write_text('someone@gmail.com\n')
        p = self.add('someone@gmail.com')
        self.assertEqual(p.returncode, 0)
        self.assertIn('already set up', p.stdout)
        self.assertIsNone(self.read('fork-args'))

    def test_resume_an_interrupted_setup(self):
        pending = self.home / '.config/mutt/.mw-pending'
        pending.mkdir(parents=True)
        (pending / 'record').write_text('v1\nsomeone@gmail.com\n')
        self.add('someone@gmail.com')
        self.assertTrue(self.read('fork-stdin').startswith('resume\nyes\n'))

    def test_failed_setup_says_how_to_continue(self):
        (self.state / 'fork-exit').write_text('1')
        p = self.add('someone@gmail.com')
        self.assertEqual(p.returncode, 1)
        self.assertIn("vertrice mail add someone@gmail.com' again", p.stderr)
        self.assertFalse((self.home / '.local/state/vertrice/mail/someone@gmail.com').exists())

    def test_own_domain_on_google_by_mail_servers(self):
        (self.state / 'mx').write_text('10 aspmx.l.google.com.\n')
        p = self.add('me@example.org')
        self.assertIn('google mail', p.stdout)
        self.assertIn('-i imap.gmail.com', self.read('fork-args'))

    def test_other_provider_by_autoconfig(self):
        (self.state / 'autoconfig').write_text(
            '<clientConfig><emailProvider><incomingServer type="imap"><hostname>imap.example.net</hostname>'
            '<port>993</port></incomingServer>\n<outgoingServer type="smtp"><hostname>smtp.example.net</hostname>'
            '<port>587</port></outgoingServer></emailProvider></clientConfig>\n'.replace('><', '>\n<'))
        p = self.add('me@example.net')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('-i imap.example.net -I 993', self.read('fork-args'))
        self.assertIn('account password', p.stdout)

    def test_unknown_provider_lets_the_fork_ask(self):
        p = self.add('me@nowhere.invalid')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.read('fork-args').split(), ['--password-stdin', '-a', 'me@nowhere.invalid'])

    def test_outlook_prepares_pizauth_once(self):
        for _ in range(2):
            p = self.add('me@outlook.com')
            self.assertEqual(p.returncode, 4)
        conf = (self.home / '.config/pizauth.conf').read_text()
        self.assertEqual(conf.count('account "me@outlook.com"'), 1)
        self.assertIn('9e5f94bc-e8a4-4e73-b8be-63364c29d753', conf)
        self.assertIn('pizauth show me@outlook.com', p.stdout)

    def test_proton_needs_bridge_certificate(self):
        p = self.add('me@proton.me')
        self.assertIn('Bridge', p.stdout)
        self.assertIn('proton-cert.pem', p.stdout)
        self.assertIn('-i 127.0.0.1 -I 1143', self.read('fork-args'))

    def test_typed_when_no_clipboard(self):
        p = self.add('someone@gmail.com', answers='t\ntyped secret\n', env={'DISPLAY': ''})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.read('fork-stdin'), 'yes\ntyped secret\nlater\n')

    def test_multiline_clipboard_is_not_used(self):
        (self.state / 'clipboard').write_text('one\ntwo\n')
        p = self.add('someone@gmail.com', answers='\nretyped\n')
        self.assertIn('more than one line', p.stdout)
        self.assertEqual(self.read('fork-stdin'), 'yes\nretyped\nlater\n')

    def test_moved_data_home(self):
        # The provider table ships with the scripts, not in XDG_DATA_HOME.
        p = self.add('someone@gmail.com', env={'XDG_DATA_HOME': str(self.state / 'elsewhere')})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('https://myaccount.google.com/apppasswords', p.stdout)

    def test_check(self):
        self.assertIn('No mail accounts yet', self.add(None, script='vertrice-mail-check').stdout)
        (self.state / 'accounts').write_text('a@gmail.com\nb@icloud.com\n')
        box = self.home / '.local/share/mail/a@gmail.com/INBOX'
        for d, n in (('cur', 3), ('new', 2)):
            (box / d).mkdir(parents=True)
            for i in range(n):
                (box / d / f'm{i}').write_text('x')
        (self.home / '.local/state/vertrice/mail').mkdir(parents=True)
        (self.home / '.local/state/vertrice/mail/a@gmail.com').write_text('google\n')
        out = self.add(None, script='vertrice-mail-check').stdout
        self.assertRegex(out, r'a@gmail.com\s+google\s+5 messages \(2 new\)')
        self.assertIn('b@icloud.com', out)
        self.assertIn('not downloaded yet', out)


@unittest.skipUnless(shutil.which('curl') and shutil.which('openssl'), 'needs curl and openssl')
class RealSmtp(unittest.TestCase):
    """Real curl against a fake implicit-TLS SMTP server: the sending login
    check accepts the right secret and reports a wrong one."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='mail-smtp-')
        t = Path(self.tmp.name)
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1', '-subj', '/CN=localhost',
                        '-addext', 'subjectAltName=IP:127.0.0.1,DNS:localhost',
                        '-keyout', str(t / 'key.pem'), '-out', str(t / 'cert.pem')], check=True, capture_output=True)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(t / 'cert.pem', t / 'key.pem')
        self.sock = socket.socket()
        self.sock.bind(('127.0.0.1', 0))
        self.sock.listen(4)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self.serve, args=(ctx,), daemon=True).start()
        self.home = t / 'home'
        (self.home / '.local/share/openbsd/mail').mkdir(parents=True)
        (self.home / '.local/bin/openbsd').mkdir(parents=True)
        install(self.home)
        (self.home / '.local/share/openbsd/mail/providers').write_text(
            f'fixture\tfixture.test\t-\t127.0.0.1:1\t127.0.0.1:{self.port}\tpassword\t-\n')
        self.bin = t / 'bin'
        self.bin.mkdir()
        (self.bin / 'vertrice-mail').write_text('#!/bin/sh\n[ "$1" = -l ] && exit 1\ncat >/dev/null\n')
        (self.bin / 'vertrice-mail').chmod(0o755)
        prerequisites(self.bin, self.home)
        self.cert = t / 'cert.pem'

    def serve(self, ctx):
        import base64
        while True:
            try:
                raw, _ = self.sock.accept()
            except OSError:
                return
            with ctx.wrap_socket(raw, server_side=True) as c:
                f = c.makefile('rwb')
                def say(s):
                    f.write(s.encode() + b'\r\n'); f.flush()
                say('220 fixture')
                for line in f:
                    cmd = line.decode().strip()
                    if cmd.upper().startswith('EHLO'):
                        say('250-fixture'); say('250 AUTH PLAIN')
                    elif cmd.upper().startswith('AUTH PLAIN'):
                        arg = cmd.split(' ', 2)[2] if cmd.count(' ') >= 2 else None
                        if arg is None:
                            say('334 '); arg = f.readline().decode().strip()
                        ok = base64.b64decode(arg).split(b'\0')[-1] == b'right one'
                        say('235 ok' if ok else '535 no')
                    elif cmd.upper().startswith('QUIT'):
                        say('221 bye'); break
                    else:
                        say('250 ok')

    def tearDown(self):
        self.sock.close()
        self.tmp.cleanup()

    def run_add(self, secret):
        env = {'HOME': str(self.home), 'PATH': f'{self.bin}:/usr/bin:/bin:/usr/local/bin', 'DISPLAY': '',
               'SSL_CERT_FILE': str(self.cert), 'LC_ALL': 'C'}
        return subprocess.run([SH, str(self.home / '.local/bin/openbsd/vertrice-mail-add'), 'me@fixture.test'],
                              input=f't\n{secret}\n', capture_output=True, text=True, timeout=60, env=env)

    def test_right_secret(self):
        p = self.run_add('right one')
        self.assertIn('Sending login works', p.stdout, p.stdout + p.stderr)

    def test_wrong_secret(self):
        p = self.run_add('wrong one')
        self.assertNotEqual(p.returncode, 0)
        self.assertIn('refused that secret', p.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=1)
