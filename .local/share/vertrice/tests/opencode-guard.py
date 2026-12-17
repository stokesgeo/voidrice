#!/usr/bin/env python3
"""OpenCode's side of the agent guard: guard.py --opencode's permissions,
judged as OpenCode MODEL judges a tool's request (packages/core/src:
util/wildcard.ts match, permission/policy.ts evaluate, last match wins
across layers; case matters for paths on OpenBSD) after the default
agent's own rules (schema/src/agent.ts), with a scratch home
with the guard's private list. Given the generation vertrice-opencode-setup
selected, it fails when that is another release: read those files in it and
bring this model and MODEL up to date. A rollback from MODEL's release (the
generation's APP/skip names it) is not another release to model.
Usage: opencode-guard.py REPO [GENERATION]"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

repo = Path(sys.argv[1])
MODEL = 'v2.5.1'  # the OpenCode release this model was read from
if len(sys.argv) > 2:
    built = json.loads((Path(sys.argv[2]) / 'installation.json').read_text())['tag']
    # After `vertrice rollback opencode` from MODEL's release, the one before
    # it is installed on purpose; the model stays MODEL's.
    skip = Path(sys.argv[2]).parents[1] / 'skip'
    if built != MODEL and not (skip.is_file() and skip.read_text().strip() == MODEL):
        sys.exit(f'OpenCode {built} is installed; this model of its permissions is {MODEL}\'s. Read '
                 'packages/core/src/util/wildcard.ts, permission/policy.ts and schema/src/agent.ts in that release '
                 'and bring opencode-guard.py up to date.')
checker = repo / '.local/share/openbsd/guard/guard.py'
DEFAULT = [{'action': '*', 'resource': '*', 'effect': 'allow'},
           {'action': 'read', 'resource': '*.env', 'effect': 'ask'},
           {'action': 'read', 'resource': '*.env.*', 'effect': 'ask'},
           {'action': 'read', 'resource': '*.env.example', 'effect': 'allow'},
           {'action': 'question', 'resource': '*', 'effect': 'allow'}]


def match(text, pattern):
    """Wildcard.match: * anything, ? one character, a trailing ' *' optional."""
    escaped = re.sub(r'[.+^${}()|\[\]\\]', lambda m: '\\' + m.group(0), pattern.replace('\\', '/'))
    escaped = escaped.replace('*', '.*').replace('?', '.')
    if escaped.endswith(' .*'):
        escaped = escaped[:-3] + '( .*)?'
    return re.fullmatch(escaped, text.replace('\\', '/'), re.S) is not None


def effect(action, resource, rules):
    """evaluate for one resource: the last rule that fits, else ask. (A deny
    found so is final; saved answers of Always come after the configured
    rules, so they can lift an ask but not a deny.)"""
    fits = [r for r in rules if match(action, r['action']) and match(resource, r['resource'])]
    return fits[-1]['effect'] if fits else 'ask'


with tempfile.TemporaryDirectory(prefix='opencode-guard-') as scratch:
    home = os.path.realpath(scratch)
    project = home + '/proj'
    os.makedirs(project)

    def rules(directory, content=None):
        env = {'HOME': home, 'PATH': os.environ['PATH'], 'PYTHONDONTWRITEBYTECODE': '1'}
        if content is not None:
            env['OPENCODE_CONFIG_CONTENT'] = content
        r = subprocess.run([sys.executable, str(checker), '--opencode', directory], capture_output=True, text=True,
                           env=env, check=True)
        return json.loads(r.stdout)

    config = rules(project)
    assert set(config) == {'permissions'}, config
    assert all(set(r) == {'action', 'resource', 'effect'} and r['effect'] in ('allow', 'ask', 'deny')
               for r in config['permissions'])
    in_project = DEFAULT + config['permissions']
    in_home = DEFAULT + rules(home)['permissions']
    key = home + '/.ssh/id_ed25519'
    cases = [
        # A private key, read from outside the home and from the home itself.
        (in_project, 'external_directory', home + '/.ssh/*', 'deny'),
        (in_project, 'read', key, 'deny'),
        (in_home, 'read', '.ssh/id_ed25519', 'deny'),
        (in_home, 'edit', '.config/pi/auth.json', 'deny'),
        (in_project, 'shell', 'cat ~/.ssh/id_ed25519', 'deny'),
        (in_project, 'shell', 'cat $HOME/.ssh/id_ed25519', 'deny'),
        (in_project, 'shell', f'cat {key}', 'deny'),
        # Dependencies: asked about; OpenBSD packages and ordinary commands are not.
        (in_project, 'shell', 'npm install foo', 'ask'),
        (in_project, 'shell', 'npm ci', 'ask'),
        (in_project, 'shell', 'FOO=1 npm install foo', 'ask'),
        (in_project, 'shell', '/usr/local/bin/npm install foo', 'ask'),
        (in_project, 'shell', 'pip install requests', 'ask'),
        (in_project, 'shell', 'python3 -m pip install requests', 'ask'),
        (in_project, 'shell', 'pkg_add foo', 'allow'),
        (in_project, 'shell', 'doas pkg_add foo', 'allow'),
        (in_project, 'shell', 'npm test', 'allow'),
        (in_project, 'shell', 'make test', 'allow'),
        (in_project, 'edit', 'package.json', 'ask'),
        (in_project, 'edit', 'web/package.json', 'ask'),
        (in_project, 'edit', 'src/a.c', 'allow'),
        # Outside the project: asked about; inside: as OpenCode has it.
        (in_project, 'external_directory', '/etc/*', 'ask'),
        (in_project, 'read', 'src/a.c', 'allow'),
        (in_project, 'read', '.env', 'ask'),
    ]
    bad = [f'{action} {resource}: {effect(action, resource, rs)}, want {want}'
           for rs, action, resource, want in cases if effect(action, resource, rs) != want]
    merged = rules(project, '{"model": "m", "permissions": [{"action": "x", "resource": "*", "effect": "deny"}]}')
    if merged.get('model') != 'm' or merged['permissions'][0]['action'] != 'x' or \
            merged['permissions'][1:] != config['permissions']:
        bad.append('a configuration already in OPENCODE_CONFIG_CONTENT is not kept, with the guard last')

if bad:
    sys.exit('\n'.join(bad))
print(f'PASS opencode guard: {len(cases)} requests allowed, asked about or refused as the rules say')
