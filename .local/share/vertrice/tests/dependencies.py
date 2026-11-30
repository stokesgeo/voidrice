#!/usr/bin/env python3
"""Dependencies: Crush's dependency hook refuses npm-family installs (exit 2)
and leaves the rest; and every npm package a Vertrice setup installs is on
the owner's approved list. Usage: dependencies.py REPO"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

repo = Path(sys.argv[1])
failures = []

hook = repo / '.local/share/openbsd/crush/dependency-hook'
for tool, command, want in [
        ('bash', 'npm install left-pad', 2), ('bash', 'cd web && npm ci', 2), ('bash', 'npx create-x', 2),
        ('bash', 'pnpm add x', 2), ('bash', 'yarn add x', 2), ('bash', 'bun add x', 2),
        ('bash', 'npm test', 0), ('bash', 'pip install x', 0), ('bash', 'doas pkg_add jq', 0),
        ('bash', 'uv sync --frozen', 0), ('view', 'npm install', 0)]:
    event = {'tool_name': tool, 'tool_input': {'command': command, 'file_path': command}}
    r = subprocess.run([sys.executable, str(hook)], input=json.dumps(event), capture_output=True, text=True,
                       env={'PATH': os.environ['PATH']})
    if r.returncode != want or (want == 2 and 'ask the owner' not in r.stderr):
        failures.append(f'hook {tool} {command!r}: exit {r.returncode}, want {want}: {r.stderr.strip()}')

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
print(f'PASS dependencies: hook refuses npm installs only; {len(installed)} npm packages all approved')
