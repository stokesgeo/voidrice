#!/usr/bin/env python3
"""vertrice mail add and status, with stand-ins for vertrice-mail (mutt-wizard,
tested on its own), vertrice-mail-sync, pizauth, xclip, dig and curl. Nothing reaches
a real provider.
Usage: mail-add.py REPO [SHELL]"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(sys.argv[1]).resolve()
SH = sys.argv[2] if len(sys.argv) > 2 else (shutil.which('oksh') or shutil.which('ksh') or 'sh')
del sys.argv[1:]
SECRET = 'abcd efgh ijkl mnop'

# vertrice-mail: records its arguments and stdin; -l lists $STATE/accounts.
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
# printf: OpenBSD sh has no printf builtin, so the scripts' printf is this
# one, found on PATH. It logs its arguments, where a secret must never be.
PRINTF = '#!/bin/sh\necho "$*" >>"$STATE/printf-argv"\nexec /usr/bin/printf "$@"\n'
# Every secret a case gives; none may reach an argument list.
SECRETS = (SECRET, 'typed secret', 'retyped')
# curl: autoconfig fetches print $STATE/autoconfig.
CURL = '#!/bin/sh\ncat "$STATE/autoconfig" 2>/dev/null || exit 22\n'
# pizauth: no token until $STATE/signed-in; refresh gives the sign-in link,
# as the real one words it.
PIZAUTH = r"""#!/bin/sh
echo "$*" >>"$STATE/pizauth"
case $1 in
server) [ ! -e "$STATE/pizauth-up" ] || exit 1; : >"$STATE/pizauth-up" ;;
show) [ -e "$STATE/signed-in" ] && echo TOKEN-fixture ;;
refresh) echo 'ERROR - Access token unavailable until authorised with URL https://login.example/authorize?client_id=x&state=y' >&2; exit 1 ;;
dump) echo 'DUMP TOKEN-fixture' ;;
restore) cat >"$STATE/restored" ;;
esac
"""
# age: -R RECIPIENTS -o OUT stands for encrypting standard input to them.
AGE = '#!/bin/sh\n[ "$1" = -R ] && [ "$3" = -o ] || exit 1\ncat >"$STATE/pizauth-dumped"\necho "encrypted to $2" >"$4"\n'
SYNC = '#!/bin/sh\necho "$*" >"$STATE/sync-args"\n'
# age-keygen: -pq only when $STATE/pq exists (age 1.3+), as older age
# refuses the flag; -o never overwrites; -y prints the file's recipient.
AGE_KEYGEN = r'''#!/bin/sh
[ -e "$STATE/keygen-fails" ] && exit 1
pq=
if [ "$1" = -pq ]; then
	[ -e "$STATE/pq" ] || { echo 'flag provided but not defined: -pq' >&2; exit 2; }
	pq=pq1 && shift
fi
case $1 in
-o) [ ! -e "$2" ] && printf '# public key: age1%sfixture\nAGE-SECRET-KEY-%sFIXTURE\n' "$pq" "$pq" >"$2" ;;
-y) sed -n 's/^# public key: //p' "$2" ;;
*) exit 1 ;;
esac
'''
STORE = '.local/share/vertrice-mail-passage'


def prerequisites(bin, home):
    """The commands vertrice mail add checks for, as stand-ins, and mail's passage store."""
    for name in ('mbsync', 'msmtp', 'neomutt', 'passage', 'age'):
        (bin / name).write_text('#!/bin/sh\nexit 1\n')
        (bin / name).chmod(0o755)
    (bin / 'age-keygen').write_text(AGE_KEYGEN)
    (bin / 'age-keygen').chmod(0o755)
    (home / STORE / 'store').mkdir(parents=True)
    (home / STORE / 'identities').write_text('AGE-SECRET-KEY-EXISTING\n')
    (home / STORE / 'store/.age-recipients').write_text('age1existing\n')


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
        (self.home / '.local/share/openbsd/mail/mutt-wizard/runtime/share').mkdir(parents=True)
        shutil.copy(REPO / '.local/share/openbsd/mail/mutt-wizard/runtime/share/domains.csv',
                    self.home / '.local/share/openbsd/mail/mutt-wizard/runtime/share')
        install(self.home)
        for name, body in (('vertrice-mail', FORK), ('vertrice-mail-sync', SYNC), ('xclip', XCLIP), ('dig', DIG),
                           ('curl', CURL), ('printf', PRINTF)):
            (self.bin / name).write_text(body)
            (self.bin / name).chmod(0o755)
        prerequisites(self.bin, self.home)
        (self.state / 'clipboard').write_text(SECRET + '\n')
        self.env = {'HOME': str(self.home), 'PATH': f'{self.bin}:/usr/bin:/bin', 'STATE': str(self.state),
                    'DISPLAY': ':0', 'LC_ALL': 'C'}

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, addr, answers='\n', script='vertrice-mail-add', env=None):
        p = subprocess.run([SH, str(self.home / '.local/bin/openbsd' / script), *([addr] if addr else [])],
                           input=answers, capture_output=True, text=True, timeout=30, env={**self.env, **(env or {})})
        for secret in SECRETS:
            self.assertNotIn(secret, self.read('printf-argv') or '', 'a secret in printf arguments')
        return p

    def read(self, name):
        p = self.state / name
        return p.read_text() if p.exists() else None

    def test_google(self):
        p = self.add('Someone@Gmail.com')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('https://myaccount.google.com/apppasswords', p.stdout)
        self.assertEqual(self.read('fork-args').split(), ['-x', '-a', 'someone@gmail.com', '-i', 'imap.gmail.com', '-I', '993',
                                                          '-s', 'smtp.gmail.com', '-S', '465'])
        self.assertEqual(self.read('fork-stdin'), f'{SECRET}\n')
        self.assertNotIn(SECRET, self.read('fork-args'))
        self.assertEqual(self.read('sync-args'), 'someone@gmail.com\n', 'the first download')
        self.assertEqual(self.read('xclip'), 'cleared\n', 'clipboard cleared after reading')
        self.assertEqual((self.home / '.local/state/vertrice/mail/someone@gmail.com').read_text(), 'google\n')
        self.assertIn('Mail is set up for someone@gmail.com.', p.stdout)
        self.assertNotIn(SECRET, p.stdout + p.stderr)

    def test_printf_stand_in_is_the_one_run(self):
        # Without this, a shell with a printf builtin would pass the argument
        # checks in add() unobserved; that shell has no arguments to leak.
        subprocess.run([SH, '-c', 'printf %s observed'], env=self.env, capture_output=True, check=True)
        if self.read('printf-argv') != '%s observed\n':
            self.skipTest(f'{SH} has printf built in: no printf arguments to observe')
        (self.state / 'printf-argv').unlink()
        self.add('someone@gmail.com')
        self.assertIsNotNone(self.read('fork-stdin'), 'setup went on')

    @unittest.skipUnless(os.access('/usr/bin/ktrace', os.X_OK), 'needs OpenBSD ktrace')
    def test_secret_in_no_argument_or_environment(self):
        # ktrace -i follows every command the setup runs: x records each
        # one's arguments, X its environment.
        trace = self.state / 'ktrace.out'
        p = subprocess.run(['/usr/bin/ktrace', '-i', '-t', 'xX', '-f', str(trace),
                            SH, str(self.home / '.local/bin/openbsd/vertrice-mail-add'), 'someone@gmail.com'],
                           input='\n', capture_output=True, text=True, timeout=60, env=self.env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        dump = subprocess.run(['/usr/bin/kdump', '-t', 'xX', '-f', str(trace)],
                              capture_output=True, text=True, check=True).stdout.replace('\\\n\t', '')
        self.assertIn('vertrice-mail', dump)
        self.assertNotIn(SECRET, dump)

    def test_secret_already_in_passage_is_not_asked_for(self):
        # As after importing credentials: the address alone sets mail up.
        (self.home / STORE / 'store/someone@gmail.com.age').write_text('age-encrypted\n')
        p = self.add('someone@gmail.com', answers='')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn('Copy it', p.stdout)
        self.assertEqual(self.read('fork-args').split()[:2], ['-a', 'someone@gmail.com'])
        self.assertEqual(self.read('fork-stdin'), '')
        self.assertIsNone(self.read('xclip'), 'the clipboard is left alone')

    def test_missing_command_stops_before_asking(self):
        if shutil.which('mbsync', path='/usr/bin:/bin'):
            self.skipTest('mbsync installed on this machine')
        (self.bin / 'mbsync').unlink()
        p = self.add('someone@gmail.com')
        self.assertEqual(p.returncode, 1)
        self.assertIn('install these first: mbsync', p.stderr)
        self.assertNotIn('Copy it', p.stdout)
        self.assertIsNone(self.read('fork-args'))

    def test_existing_store_untouched(self):
        p = self.add('someone@gmail.com')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual((self.home / STORE / 'identities').read_text(), 'AGE-SECRET-KEY-EXISTING\n')
        self.assertEqual((self.home / STORE / 'store/.age-recipients').read_text(), 'age1existing\n')
        self.assertNotIn('Made', p.stdout)

    def made(self, env=None):
        shutil.rmtree(self.home / STORE)
        p = self.add('someone@gmail.com', env=env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIsNotNone(self.read('fork-args'), 'setup went on')
        self.assertIn('https://myaccount.google.com/apppasswords', p.stdout)
        return p

    def test_no_store_makes_post_quantum_key(self):
        (self.state / 'pq').touch()
        p = self.made()
        store = self.home / STORE
        self.assertIn(f'Made a key and a passage store for mail at {store} '
                      '(post-quantum ML-KEM-768 with X25519, no passphrase).', p.stdout)
        self.assertEqual((store / 'identities').stat().st_mode & 0o777, 0o600)
        self.assertEqual((store / 'store/.age-recipients').read_text(), 'age1pq1fixture\n')
        # A second address reuses the store and makes no other key.
        p = self.add('other@gmail.com')
        self.assertNotIn('Made', p.stdout)
        self.assertIn('AGE-SECRET-KEY-pq1FIXTURE', (store / 'identities').read_text())

    def test_no_store_older_age_makes_x25519_key(self):
        p = self.made()
        self.assertIn('(X25519, no passphrase)', p.stdout)
        self.assertEqual((self.home / STORE / 'store/.age-recipients').read_text(), 'age1fixture\n')

    def test_key_from_a_stopped_run_is_reused(self):
        (self.home / STORE / 'store/.age-recipients').unlink()
        p = self.add('someone@gmail.com')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('Made a passage store for mail', p.stdout)
        self.assertEqual((self.home / STORE / 'identities').read_text(), 'AGE-SECRET-KEY-EXISTING\n')

    def test_no_key_made_stops_before_asking(self):
        shutil.rmtree(self.home / STORE)
        (self.state / 'keygen-fails').touch()
        p = self.add('someone@gmail.com')
        self.assertEqual(p.returncode, 1)
        self.assertIn('could not make a key for mail', p.stderr)
        self.assertNotIn('Copy it', p.stdout)
        self.assertIsNone(self.read('fork-args'))

    def test_store_from_environment(self):
        store = self.state / 'mail-passage'
        self.made(env={'VERTRICE_MAIL_PASSAGE': str(store)})
        self.assertTrue((store / 'store/.age-recipients').is_file())
        self.assertFalse((self.home / STORE).exists())

    @unittest.skipUnless(shutil.which('age') and shutil.which('age-keygen'), 'needs age')
    def test_real_age_key_needs_no_passphrase(self):
        # Real age-keygen; the kind it makes depends on the age installed.
        for name in ('age', 'age-keygen'):
            (self.bin / name).unlink()
            (self.bin / name).symlink_to(shutil.which(name))
        p = self.made()
        self.assertRegex(p.stdout, r'\((post-quantum ML-KEM-768 with X25519|X25519), no passphrase\)')
        store = self.home / STORE
        self.assertEqual((store / 'identities').stat().st_mode & 0o777, 0o600)
        # No passphrase: it decrypts with no terminal to ask on.
        enc = subprocess.run(['age', '-e', '-R', str(store / 'store/.age-recipients')],
                             input=b'x', capture_output=True, check=True).stdout
        dec = subprocess.run(['age', '-d', '-i', str(store / 'identities')], input=enc,
                             capture_output=True, start_new_session=True)
        self.assertEqual(dec.stdout, b'x', dec.stderr)
        if shutil.which('bash'):
            # Vertrice's passage keeps and reads a secret in that store, as cron's PassCmd does.
            passage = [str(REPO / '.local/bin/openbsd/passage')]
            env = {'PATH': os.environ['PATH'], 'HOME': str(self.home), 'PASSAGE_DIR': str(store / 'store'),
                   'PASSAGE_IDENTITIES_FILE': str(store / 'identities')}
            subprocess.run(['sh', *passage, 'insert', '-m', '-f', 'a@b.invalid'], input='secret\n',
                           text=True, capture_output=True, env=env, check=True)
            shown = subprocess.run(['sh', *passage, 'show', 'a@b.invalid'], text=True, capture_output=True,
                                   env=env, stdin=subprocess.DEVNULL)
            self.assertEqual(shown.stdout, 'secret\n', shown.stderr)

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

    def test_failed_setup_says_how_to_continue(self):
        (self.state / 'fork-exit').write_text('1')
        p = self.add('someone@gmail.com')
        self.assertEqual(p.returncode, 1)
        self.assertIn("vertrice mail add someone@gmail.com' again", p.stderr)
        self.assertFalse((self.home / '.local/state/vertrice/mail/someone@gmail.com').exists())
        self.assertIsNone(self.read('sync-args'))

    def test_refused_secret_is_not_kept(self):
        (self.bin / 'vertrice-mail').write_text(
            FORK.replace('cat >', f'cat >"$HOME/{STORE}/store/someone@gmail.com.age"; : >'))
        (self.state / 'fork-exit').write_text('1')
        p = self.add('someone@gmail.com')
        self.assertEqual(p.returncode, 1)
        self.assertFalse((self.home / STORE / 'store/someone@gmail.com.age').exists())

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
        self.assertIn('-i imap.example.net -I 993 -s smtp.example.net -S 587', self.read('fork-args'))
        self.assertIn('account password', p.stdout)

    def test_mutt_wizard_table(self):
        p = self.add('me@126.com')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('-i imap.126.com -I 993 -s smtp.126.com -S 587', self.read('fork-args'))

    def test_unknown_provider_asks_for_its_servers(self):
        p = self.add('me@nowhere.invalid', answers='imap.nowhere.invalid:993\nsmtp.nowhere.invalid:465\n\n')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.read('fork-args').split(), ['-x', '-a', 'me@nowhere.invalid', '-i', 'imap.nowhere.invalid',
                                                          '-I', '993', '-s', 'smtp.nowhere.invalid', '-S', '465'])
        self.assertEqual(self.read('fork-stdin'), f'{SECRET}\n')
        p = self.add('me@nowhere.invalid', answers='imap.nowhere.invalid\n\n')
        self.assertEqual(p.returncode, 2)
        self.assertIn('host:port', p.stderr)

    def outlook(self, display=':0', run=True):
        """Stand-ins for a browser sign-in: pizauth has no token until the
        owner signs in, which the browser (xdg-open) does here, or, with no
        display, the wait itself (sleep). pizauth then runs its
        token_event_cmd, as the real one does on a new token."""
        signed = f'sh -c "$(sed -n \'s/^token_event_cmd = "\\(.*\\)";$/\\1/p\' "$HOME/.config/pizauth.conf")"; : >"$STATE/signed-in"\n'
        for name, body in (('pizauth', PIZAUTH), ('age', AGE),
                           ('xdg-open', '#!/bin/sh\necho "$1" >"$STATE/opened"\n' + signed),
                           ('sleep', '#!/bin/sh\n' + (signed if not display else ''))):
            (self.bin / name).write_text(body)
            (self.bin / name).chmod(0o755)
        return self.add('me@outlook.com', env={'DISPLAY': display}) if run else None

    def test_outlook_signs_in_through_the_browser(self):
        p = self.outlook()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        url = 'https://login.example/authorize?client_id=x&state=y'
        self.assertIn(url, p.stdout)
        self.assertEqual(self.read('opened'), url + '\n')
        self.assertEqual(self.read('pizauth').splitlines()[:3], ['server', 'show -u me@outlook.com', 'refresh me@outlook.com'])
        self.assertEqual(self.read('fork-args'), '-O -a me@outlook.com -i outlook.office365.com -I 993 -s smtp-mail.outlook.com -S 587\n')
        self.assertEqual(self.read('fork-stdin'), '')
        self.assertEqual(self.read('sync-args'), 'me@outlook.com\n')
        # The token is saved for the next start encrypted to mail's key, and nowhere else.
        dump = self.home / '.local/state/vertrice/mail/pizauth.age'
        self.assertEqual(dump.read_text(), f'encrypted to {self.home}/{STORE}/store/.age-recipients\n')
        for f in list(self.home.rglob('*')) + list(self.state.iterdir()):
            if f.is_file() and f.name != 'pizauth-dumped':
                self.assertNotIn(b'TOKEN', f.read_bytes(), f)
        self.assertEqual(self.read('pizauth-dumped'), 'DUMP TOKEN-fixture\n', 'the stand-in age was given the dump')
        conf = (self.home / '.config/pizauth.conf').read_text()
        self.assertIn(f'startup_cmd = "[ ! -s {dump} ] || age -d -i {self.home}/{STORE}/identities {dump} | pizauth restore";', conf)
        # Signed in already (another run, or restored at login): no browser.
        (self.state / 'opened').unlink()
        (self.state / 'accounts').write_text('')
        self.assertEqual(self.add('me@outlook.com').returncode, 0)
        self.assertIsNone(self.read('opened'))
        self.assertIn('reload', self.read('pizauth'))

    def test_outlook_token_dump_is_read_back_only_with_mails_key(self):
        # Real age: what pizauth.conf saves on a new token, its startup_cmd restores.
        tools = [shutil.which(n, path='/usr/local/bin:/usr/bin:/bin') for n in ('age', 'age-keygen')]
        if not all(tools):
            self.skipTest('needs age')
        shutil.rmtree(self.home / STORE)
        self.outlook(run=False)
        for tool in tools:  # the real ones in place of the stand-ins, from the first key on
            (self.bin / Path(tool).name).unlink()
            (self.bin / Path(tool).name).symlink_to(tool)
        p = self.add('me@outlook.com')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        dump = self.home / '.local/state/vertrice/mail/pizauth.age'
        self.assertIn(b'age-encryption.org', dump.read_bytes())
        self.assertNotIn(b'TOKEN', dump.read_bytes())
        conf = (self.home / '.config/pizauth.conf').read_text()
        start = conf.split('startup_cmd = "')[1].split('";')[0]
        subprocess.run(['sh', '-c', start], check=True, env=self.env, stdin=subprocess.DEVNULL, timeout=30)
        self.assertEqual(self.read('restored'), 'DUMP TOKEN-fixture\n')

    def test_outlook_without_a_display_prints_the_link_and_waits(self):
        p = self.outlook(display='')
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('https://login.example/authorize?client_id=x&state=y', p.stdout)
        self.assertIsNone(self.read('opened'))
        self.assertIn('-O -a me@outlook.com', self.read('fork-args'))

    def test_outlook_never_signed_in_sets_nothing_up(self):
        self.outlook()
        for name in ('xdg-open', 'sleep'):  # a browser nobody signs in with
            (self.bin / name).write_text('#!/bin/sh\n')
        for name in ('signed-in', 'fork-args'):
            (self.state / name).unlink()
        p = self.add('me@outlook.com')
        self.assertEqual(p.returncode, 1)
        self.assertIn('no sign-in', p.stderr)
        self.assertIsNone(self.read('fork-args'))

    def test_outlook_client_id_is_in_one_place(self):
        for addr in ('me@outlook.com', 'other@hotmail.com'):
            self.outlook()
            p = self.add(addr)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        script = (REPO / '.local/bin/openbsd/vertrice-mail-add').read_text()
        self.assertEqual(script.count('9e5f94bc-e8a4-4e73-b8be-63364c29d753'), 1)
        conf = (self.home / '.config/pizauth.conf').read_text()
        self.assertEqual(conf.count('client_id = "9e5f94bc-e8a4-4e73-b8be-63364c29d753";'), 2)
        self.assertEqual(conf.count('client_id'), 2)
        self.assertEqual(conf.count('account "me@outlook.com"'), 1)
        self.assertEqual(conf.count('token_event_cmd'), 1)

    def test_outlook_needs_pizauth(self):
        p = self.add('me@outlook.com')
        self.assertEqual(p.returncode, 1)
        self.assertIn('install these first: pizauth', p.stderr)

    def test_proton_needs_bridge_certificate(self):
        p = self.add('me@proton.me')
        self.assertIn('Bridge', p.stdout)
        self.assertIn('proton-cert.pem', p.stdout)
        # isync needs a name for TLS, not 127.0.0.1.
        self.assertIn('-i localhost -I 1143 -s localhost -S 1025', self.read('fork-args'))

    def test_typed_when_no_clipboard(self):
        p = self.add('someone@gmail.com', answers='t\ntyped secret\n', env={'DISPLAY': ''})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(self.read('fork-stdin'), 'typed secret\n')

    def test_multiline_clipboard_is_not_used(self):
        (self.state / 'clipboard').write_text('one\ntwo\n')
        p = self.add('someone@gmail.com', answers='\nretyped\n')
        self.assertIn('more than one line', p.stdout)
        self.assertEqual(self.read('fork-stdin'), 'retyped\n')

    def test_moved_data_home(self):
        # The provider table ships with the scripts, not in XDG_DATA_HOME.
        p = self.add('someone@gmail.com', env={'XDG_DATA_HOME': str(self.state / 'elsewhere')})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn('https://myaccount.google.com/apppasswords', p.stdout)

    def test_status(self):
        self.assertIn('No mail accounts yet', self.add(None, script='vertrice-mail-status').stdout)
        (self.state / 'accounts').write_text('a@gmail.com\nb@icloud.com\n')
        box = self.home / '.local/share/mail/a@gmail.com/INBOX'
        for d, n in (('cur', 3), ('new', 2)):
            (box / d).mkdir(parents=True)
            for i in range(n):
                (box / d / f'm{i}').write_text('x')
        (self.home / '.local/state/vertrice/mail').mkdir(parents=True)
        (self.home / '.local/state/vertrice/mail/a@gmail.com').write_text('google\n')
        out = self.add(None, script='vertrice-mail-status').stdout
        self.assertRegex(out, r'a@gmail.com\s+google\s+5 messages \(2 new\)')
        self.assertIn('b@icloud.com', out)
        self.assertIn('not downloaded yet', out)


class Passage(unittest.TestCase):
    def test_vendored_passage_matches_its_pins(self):
        import hashlib, re
        root = REPO / '.local/share/openbsd/passage'
        pins = re.findall(r'^SHA256 \((.+)\) = ([0-9a-f]{64})$', (root / 'SHA256').read_text(), re.M)
        self.assertEqual(sorted(name for name, _ in pins), ['COPYING', 'passage', 'platform/openbsd.sh'])
        for name, digest in pins:
            self.assertEqual(hashlib.sha256((root / name).read_bytes()).hexdigest(), digest, name)


if __name__ == '__main__':
    unittest.main(verbosity=1)
