#!/usr/bin/env python3
"""Hermes's side of the agent guard: the vertrice-guard plugin's pre_tool_call
answers (approve sends a call to Hermes's prompt, block refuses it, None lets
it run), with someone to answer, with no one, and in yolo mode. Hermes's own
approval module is a stand-in; a scratch home.
Usage: hermes-guard.py REPO"""
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import types

sys.dont_write_bytecode = True
repo = Path(sys.argv[1])
plugin = repo / '.local/share/openbsd/hermes/guard/__init__.py'

# Hermes's tools.approval and tools.approval_context, as the plugin reads them.
state = {'cli': True, 'yolo': False}
approval = types.ModuleType('tools.approval')
approval._presence = lambda: (None, state['cli'], False, False)
approval._yolo_active = lambda: state['yolo']
approval_context = types.ModuleType('tools.approval_context')
approval_context._get_approval_mode = lambda: 'manual'
tools = types.ModuleType('tools')
tools.approval, tools.approval_context = approval, approval_context
sys.modules.update({'tools': tools, 'tools.approval': approval, 'tools.approval_context': approval_context})

with tempfile.TemporaryDirectory(prefix='hermes-guard-') as scratch:
    home = os.path.realpath(scratch)
    os.environ['HOME'] = home
    project = home + '/proj'
    os.makedirs(project)
    os.environ['TERMINAL_CWD'] = project
    spec = importlib.util.spec_from_file_location('vertrice_guard_plugin', plugin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    hooks = {}
    module.register(types.SimpleNamespace(register_hook=lambda name, fn: hooks.setdefault(name, fn)))
    hook = hooks['pre_tool_call']

    def answer(tool, args, cli=True, yolo=False):
        state.update(cli=cli, yolo=yolo)
        r = hook(tool_name=tool, args=args, task_id='t', session_id='s')
        return (r or {}).get('action', 'run'), (r or {}).get('message', ''), (r or {}).get('rule_key', '')

    key = {'path': '~/.ssh/id_ed25519'}
    cases = [
        # (tool, args, someone to answer, yolo, action, in the message)
        ('read_file', {'path': 'src/a.c'}, True, False, 'run', ''),
        ('terminal', {'command': 'make test'}, True, False, 'run', ''),
        ('terminal', {'command': 'pkg_add foo'}, True, False, 'run', ''),
        ('read_file', key, True, False, 'approve', 'private'),
        ('read_file', key, False, False, 'block', 'private'),
        ('read_file', key, True, True, 'block', 'private'),
        ('terminal', {'command': 'cat ~/.ssh/id_ed25519'}, False, False, 'block', 'private'),
        ('execute_code', {'code': 'print(open("' + home + '/.ssh/id_ed25519").read())'}, True, False,
         'approve', 'private'),
        ('terminal', {'command': 'npm install foo'}, True, False, 'approve', 'npm'),
        ('terminal', {'command': 'npm install foo'}, False, False, 'block', 'ask the owner'),
        ('patch', {'path': 'package.json', 'old_string': 'a', 'new_string': 'b'}, False, False, 'block', 'npm'),
        ('terminal', {'command': 'pip install x'}, True, False, 'approve', 'PyPI'),
        ('terminal', {'command': 'pip install x'}, False, False, 'run', ''),
        ('read_file', {'path': '/etc/passwd'}, True, False, 'approve', 'outside the project'),
        ('read_file', {'path': '/etc/passwd'}, False, False, 'run', ''),
        ('search_files', {'path': '/etc', 'pattern': 'x'}, True, True, 'run', ''),
    ]
    bad = []
    for tool, args, cli, yolo, want, said in cases:
        action, message, _ = answer(tool, args, cli, yolo)
        if action != want or said not in message:
            bad.append(f'{tool} {args} (answer={cli}, yolo={yolo}): {action} {message!r}, want {want} {said!r}')
    # An answer for the session covers a directory outside, as in Pi.
    _, _, rule = answer('read_file', {'path': '/etc/passwd'})
    if rule != 'vertrice-guard:outside:/etc':
        bad.append(f'outside rule key: {rule}')
    # Where Hermes's approval module cannot say who answers (it changed),
    # private paths and npm are refused and the rest runs.
    presence = approval._presence
    del approval._presence
    for tool, args, want in [('read_file', key, 'block'), ('terminal', {'command': 'npm install foo'}, 'block'),
                             ('terminal', {'command': 'pip install x'}, 'run'), ('read_file', {'path': 'src/a.c'}, 'run')]:
        action, message, _ = answer(tool, args)
        if action != want:
            bad.append(f'{tool} {args} without _presence: {action} {message!r}, want {want}')
    approval._presence = presence
    # No guard: refused, with the reason.
    module.GUARD = Path(home) / 'missing/guard.py'
    action, message, _ = answer('read_file', {'path': 'src/a.c'})
    if action != 'block' or 'could not run' not in message:
        bad.append(f'without the guard: {action} {message!r}')

if bad:
    sys.exit('\n'.join(bad))
print(f'PASS hermes guard: {len(cases)} calls run, sent to the prompt or refused as the rules say')
