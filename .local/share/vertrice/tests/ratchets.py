#!/usr/bin/env python3
"""ratchets.py REPO classes|javascript|gone|migrations: rules the owner's values set
(~/.agents/VALUES.md) that some existing code breaks. Existing breaks are
listed in a baseline beside this file; a new one fails, and a listed one
that is gone fails too until it is struck from the list, so a list can only
shrink.

classes     no object-oriented style: a class in Vertrice's own code fails
            unless an API forces it (a TestCase, an HTTP handler, an error,
            a test's stand-in for a pi-tui class) or it is in ratchet-classes.
javascript  JavaScript only where the host fixes it (Pi): a .js/.mjs/.cjs/.ts
            file elsewhere fails unless it is in ratchet-javascript.
gone        retired paths and names, one per line in gone, must not come
            back, except in the one-shot migrations that move them
            (.local/share/openbsd/migrations/) and their test.
migrations  a migration step more than 90 days older than the HEAD commit
            fails: check that every machine has run it, then delete it and
            add its old path to retired, which stops an update while the old
            path exists. Age is from the commit's date, not today's, so a
            commit's verdict never changes."""
import datetime
import os
import re
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
repo, check = sys.argv[1], sys.argv[2]

PY_CLASS = re.compile(r'^\s*class\s+([A-Za-z_]\w*)\s*(?:\(([^)]*)\))?\s*:')
JS_CLASS = re.compile(r'^\s*(?:export\s+)?(?:default\s+)?class\s+([A-Za-z_$][\w$]*)(?:\s+extends\s+([\w$.]+))?')
ADAPTS = {'TestCase', 'BaseHTTPRequestHandler', 'Exception', 'EventEmitter'}
# Pi's tests stand in for pi-tui's own classes with classes of the same name.
STAND_INS = ('.local/share/vertrice/tests/pi-', {'Text', 'Container'})
JS_EXT = ('.js', '.mjs', '.cjs', '.ts')
# Where the host fixes the language: Pi's extensions and what loads into Pi,
# and the tests that run them; OpenCode's build, which runs in its Vite.
HOST_FIXED = ('.config/pi/', '.local/share/vertrice/tests/pi-', '.local/share/openbsd/opencode/build.mjs')
MIGRATIONS = '.local/share/openbsd/migrations/'
# The migrations, and their test, name the old paths they move.
MOVES = (MIGRATIONS, '.local/share/vertrice/tests/migrations.py')
STEP = re.compile(r'^(\d{4}-\d{2}-\d{2})-')
MAX_AGE = 90


def files():
    out = subprocess.run(['git', '-C', repo, 'ls-files', '--cached', '--others', '--exclude-standard', '-z'],
                         check=True, capture_output=True).stdout.decode()
    return sorted(p for p in set(out.split('\0')) if p and os.path.isfile(os.path.join(repo, p)))


def text(path):
    data = open(os.path.join(repo, path), 'rb').read()
    return None if b'\0' in data else data.decode('utf-8', 'replace')


def listed(name):
    with open(os.path.join(here, name)) as f:
        return {line.strip() for line in f if line.strip() and not line.startswith('#')}


def adapts(bases):
    return any(b.strip().split('.')[-1] in ADAPTS or b.strip().endswith('Error') for b in bases if b.strip())


def classes(paths):
    found = set()
    for p in paths:
        body = text(p)
        if body is None:
            continue
        python = p.endswith('.py') or body.startswith('#!') and 'python' in body.split('\n', 1)[0]
        if not python and not p.endswith(JS_EXT):
            continue
        for line in body.splitlines():
            m = (PY_CLASS if python else JS_CLASS).match(line)
            if m and not (adapts((m.group(2) or '').split(','))
                          or p.startswith(STAND_INS[0]) and m.group(1) in STAND_INS[1]):
                found.add(f'{p}:{m.group(1)}')
    return found


def javascript(paths):
    return {p for p in paths if p.endswith(JS_EXT) and not p.startswith(HOST_FIXED)}


def ratchet(found, baseline, what):
    bad = [f'new {what}: {x}' for x in sorted(found - baseline)]
    bad += [f'{x} is gone: strike it from the baseline' for x in sorted(baseline - found)]
    return bad


def gone(paths):
    names = listed('gone')
    own = {'.local/share/vertrice/tests/gone'}
    bad = []
    for p in paths:
        bad += [f'{p}: path names retired {n}' for n in names if n in p]
        body = None if p in own or p.startswith(MOVES) else text(p)
        for i, line in enumerate((body or '').splitlines(), 1):
            bad += [f'{p}:{i}: names retired {n}' for n in names if n in line]
    return bad



def committed():
    out = subprocess.run(['git', '-C', repo, 'log', '-1', '--format=%cs', 'HEAD'],
                         check=True, capture_output=True, text=True).stdout
    return datetime.date.fromisoformat(out.strip())


def migrations(paths, day):
    bad = []
    for p in paths:
        m = STEP.match(p[len(MIGRATIONS):]) if p.startswith(MIGRATIONS) else None
        if m and (day - datetime.date.fromisoformat(m.group(1))).days > MAX_AGE:
            bad.append(f'{p}: older than {MAX_AGE} days: once every machine has run it, delete it '
                       f'and add its old path to {MIGRATIONS}retired')
    return bad


paths = files()
if check == 'classes':
    bad = ratchet(classes(paths), listed('ratchet-classes'), 'class')
elif check == 'javascript':
    bad = ratchet(javascript(paths), listed('ratchet-javascript'), 'JavaScript outside Pi')
elif check == 'gone':
    bad = gone(paths)
elif check == 'migrations':
    bad = migrations(paths, committed())
else:
    sys.exit(__doc__)
for line in bad:
    print(line)
sys.exit(1 if bad else 0)
