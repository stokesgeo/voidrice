#!/usr/bin/env python3
"""Dependencies: every npm package a Vertrice setup installs is on the
owner's approved list. Usage: dependencies.py REPO"""
from pathlib import Path
import re
import sys

repo = Path(sys.argv[1])
failures = []

approved = {line.split()[0] for line in (repo / '.local/share/openbsd/npm-approved').read_text().splitlines()
            if line.strip() and not line.startswith('#')}
setup = (repo / '.local/bin/openbsd/vertrice-pi-setup').read_text()
installed = set(re.findall(r"^PACKAGE = '([^']+)'", setup, re.M))
if not installed:
    failures.append('vertrice-pi-setup: PACKAGE not found')
for line in (repo / '.local/share/openbsd/pi/packages').read_text().splitlines():
    fields = line.split('#')[0].split()
    if fields:
        name = fields[0]
        installed.add(name.rsplit('@', 1)[0] if '@' in name[1:] else name)
opencode = (repo / '.local/bin/openbsd/vertrice-opencode-setup').read_text()
found = re.search(r"^NPM_PACKAGES = \(([^)]*)\)", opencode, re.M)
if not found:
    failures.append('vertrice-opencode-setup: NPM_PACKAGES not found')
else:
    installed |= set(re.findall(r"'([^']+)'", found.group(1)))
for name in sorted(installed - approved):
    failures.append(f'npm package {name} is installed but not on .local/share/openbsd/npm-approved')

if failures:
    sys.exit('\n'.join(failures))
print(f'PASS dependencies: {len(installed)} npm packages all approved')
