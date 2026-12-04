#!/usr/bin/env python3
"""guard.py: the agent guard every assistant checks before a tool runs, from
./rules and ~/.agents/private. A guard against an assistant's mistakes, not
a sandbox: paths and commands are matched as text.

    guard.py    read {"tool", "input", "cwd", "project"} as JSON on stdin;
                print {"verdict", "target", "reason", "question"}.

Verdicts, strongest first: private, npm, npm-list, add, outside, allow. Each
assistant asks about all but allow where it can ask; where nobody can
answer, private, npm and npm-list are refused and add and outside allowed."""
import json
import os
import re
import sys

RULES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rules')

# Tool names across the assistants: Pi, Crush, Hermes. OpenCode gets rules.
READ = {'read', 'ls', 'find', 'grep', 'view', 'glob', 'read_file', 'search_files'}
WRITE = {'edit', 'write', 'multiedit', 'write_file', 'patch'}
SHELL = {'bash': 'command', 'terminal': 'command', 'execute_code': 'code'}

REASON = {
    'npm': 'npm dependencies are high risk (install scripts, deep trees); ask the owner to approve this one.',
    'npm-list': 'This adds or changes an npm dependency, which is high risk; ask the owner to approve this one.',
    'add': ('This adds a dependency from PyPI, Go or crates.io (medium risk). Prefer an OpenBSD package; '
            'otherwise pin and lock it.'),
}
QUESTION = {
    'npm': 'npm is high risk: packages run install scripts and pull deep dependency trees. Allow this install?',
    'npm-list': 'This adds or changes an npm dependency, which is high risk. Allow the edit?',
    'add': ('This adds a dependency from PyPI, Go or crates.io (medium risk). Prefer an OpenBSD package; '
            'otherwise pin and lock it. Allow it?'),
}


def load_rules(path=RULES):
    """[(kind, words)] from the rules file."""
    rules = []
    for line in open(path).read().splitlines():
        fields = line.split()
        if fields and not fields[0].startswith('#'):
            if fields[0] not in ('npm', 'add', 'npm-list') or len(fields) < 2:
                raise ValueError(f'{path}: bad rule: {line}')
            rules.append((fields[0], fields[1:]))
    return rules


def expand(p, base, home):
    """p as an absolute path: ~ is home, relative is from base."""
    if p == '~' or p.startswith('~/'):
        p = home + p[1:]
    return os.path.normpath(os.path.join(base, p))


def private_list(home):
    """The absolute paths and globs ~/.agents/private lists."""
    try:
        lines = open(os.path.join(home, '.agents/private')).read().splitlines()
    except OSError:
        return []
    return [expand(line.strip(), home, home) for line in lines
            if line.strip() and not line.strip().startswith('#')]


def is_glob(entry):
    return any(c in entry for c in '*?[')


def glob_re(entry):
    """* within a name, ** across directories, as the private list says."""
    out = ''
    for part in re.split(r'(\*\*|\*|\?)', entry):
        out += {'**': '.*', '*': '[^/]*', '?': '[^/]'}.get(part, re.escape(part))
    return re.compile(out + '(/.*)?$')


def inside(top, p):
    return p == top or p.startswith(top.rstrip('/') + '/')


def private(p, entries):
    return any(glob_re(e).match(p) if is_glob(e) else inside(e, p) for e in entries)


def mentions(text, entries, home):
    """The first private path text names, with $HOME, ${HOME} and ~ read as
    home; globs are not looked for in text."""
    text = text.replace('${HOME}', home).replace('$HOME', home)
    text = re.sub(r'(^|[\s\'"=:])~(?=/|\s|$)', lambda m: m.group(1) + home, text)
    return next((e for e in entries if not is_glob(e) and e in text), None)


def command_re(words):
    return re.compile(r'(^|[\s;&|(`/])' + r'\s+'.join(map(re.escape, words)) + r'(?=$|[\s;&|)`])')


def judge(tool, args, cwd, project=None, home=None, rules=None, entries=None):
    """The verdict on one tool call, as a dict: verdict, and for all but
    allow target, reason (for the model) and question (for the owner)."""
    home = home or os.path.expanduser('~')
    project = project or cwd
    rules = load_rules() if rules is None else rules
    entries = private_list(home) if entries is None else entries
    args = args if isinstance(args, dict) else {}

    def verdict(kind, target, reason, question):
        return {'verdict': kind, 'target': target, 'reason': reason, 'question': question}

    text = args.get(SHELL[tool]) if tool in SHELL else None
    path = args.get('path') or args.get('file_path')
    if tool in READ | WRITE and not path and isinstance(args.get('patch'), str):
        text = args['patch']  # Hermes's patch tool names its files inside the patch
    if isinstance(text, str):
        hit = mentions(text, entries, home)
        if hit:
            return verdict('private', hit,
                           f'The command names {hit}, which ~/.agents/private lists as private; ask the user first.',
                           f'{tool} names {hit}, which ~/.agents/private lists as private. Allow this once?')
        if tool not in SHELL:
            return verdict('allow', None, None, None)
        for kind in ('npm', 'add'):
            if any(command_re(words).search(text) for k, words in rules if k == kind):
                return verdict(kind, text, REASON[kind], QUESTION[kind])
        return verdict('allow', None, None, None)
    if tool not in READ | WRITE:
        return verdict('allow', None, None, None)
    target = expand(str(path or '.'), cwd, home)
    if private(target, entries) or private(os.path.realpath(target), entries):
        return verdict('private', target, f'{target} is private (~/.agents/private); ask the user to do this themselves.',
                       f'{tool} wants {target}, which ~/.agents/private lists as private. Allow this once?')
    if tool in WRITE:
        for k, words in rules:
            name = words[0]
            if k == 'npm-list' and (os.path.basename(target) == name if '/' not in name
                                    else target == name or target.endswith('/' + name)):
                return verdict('npm-list', target, REASON['npm-list'], QUESTION['npm-list'])
    if not inside(project, target):
        return verdict('outside', target,
                       f'{target} is outside the project; ask the user, or use a tool that asks them.',
                       f'{tool} outside the project: {target}')
    return verdict('allow', None, None, None)


if __name__ == '__main__':
    if len(sys.argv) == 1:
        call = json.load(sys.stdin)
        print(json.dumps(judge(call.get('tool', ''), call.get('input') or {}, call.get('cwd') or os.getcwd(),
                               call.get('project'))))
    else:
        sys.exit('usage: guard.py < call')
