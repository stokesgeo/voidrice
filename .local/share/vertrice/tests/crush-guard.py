#!/usr/bin/env python3
"""Crush's hook into the agent guard (guard.py --crush, from crushrc): what it
refuses (exit 2) and leaves to Crush (exit 0), with a scratch home holding
~/.agents/private. Usage: crush-guard.py REPO"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

repo = Path(sys.argv[1])
hook = repo / '.local/share/openbsd/guard/guard.py'
with tempfile.TemporaryDirectory(prefix='crush-privacy-') as scratch:
    home = Path(scratch)
    (home / '.agents').mkdir()
    shutil.copy(repo / '.agents/private', home / '.agents/private')
    project = home / 'proj'
    project.mkdir()

    def run(tool, args):
        event = {'tool_name': tool, 'tool_input': args, 'cwd': str(project)}
        r = subprocess.run([sys.executable, str(hook), '--crush'], input=json.dumps(event), capture_output=True, text=True,
                           env={'HOME': str(home), 'PATH': os.environ['PATH'], 'CRUSH_PROJECT_DIR': str(project)})
        return r.returncode, r.stderr

    cases = [
        ('view', {'file_path': 'src/a.c'}, 0, ''),
        ('grep', {'pattern': 'x'}, 0, ''),
        ('view', {'file_path': str(home / 'other/notes')}, 0, ''),          # Crush asks
        ('edit', {'file_path': '~/.config/pi/settings.json'}, 0, ''),        # another harness: Crush asks
        ('view', {'file_path': '~/.ssh/id_ed25519'}, 2, 'private'),
        ('edit', {'file_path': '~/.config/pi/auth.json'}, 2, 'private'),
        ('glob', {'path': str(home / 'other'), 'pattern': '*'}, 2, 'outside the project'),
        ('grep', {'path': '~/.local/share/mail', 'pattern': 'x'}, 2, 'private'),
        ('bash', {'command': 'cat ~/.ssh/config'}, 2, 'private'),
        ('bash', {'command': 'ls $HOME/.password-store'}, 2, 'private'),
        ('bash', {'command': 'make test'}, 0, ''),
        ('bash', {'command': 'pkg_add foo'}, 0, ''),                       # OpenBSD packages
        ('bash', {'command': 'npm install left-pad'}, 2, 'ask the owner'),
        ('bash', {'command': 'cd web && npm ci'}, 2, 'ask the owner'),
        ('bash', {'command': 'pip install x'}, 0, ''),                     # Crush asks
        ('edit', {'file_path': 'package.json'}, 2, 'ask the owner'),
        ('view', {'file_path': 'package.json'}, 0, ''),
    ]
    for tool, args, want, reason in cases:
        code, err = run(tool, args)
        assert code == want and reason in err, (tool, args, code, err)
    # A guard that cannot run refuses.
    r = subprocess.run([sys.executable, str(hook), '--crush'], input='not json', capture_output=True, text=True,
                       env={'HOME': str(home), 'PATH': os.environ['PATH']})
    assert r.returncode == 2 and 'could not run' in r.stderr, (r.returncode, r.stderr)
print(f'PASS crush guard hook: {len(cases)} calls refused or left to Crush as intended')
