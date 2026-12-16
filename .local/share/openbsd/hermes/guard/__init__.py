"""vertrice-guard: every Hermes tool call goes past the agent guard
(~/.local/share/openbsd/guard), the rules Pi, Crush and OpenCode check too.
What it flags goes to Hermes's approval prompt: private paths
(the guard's list and ~/.agents/private), files outside the directory Hermes runs in, npm
installs and npm list edits, PyPI, Go and crates installs. Where nobody can
answer, or approvals are off (yolo), private paths and the npm ones are
refused and the rest allowed, as in Pi. When the guard cannot run, the call
is refused. A guard against mistakes, not a sandbox: commands are matched
as text. vertrice-hermes-setup links this folder into ~/.hermes/plugins and
enables it."""
import importlib.util
import os
from pathlib import Path

GUARD = Path(__file__).resolve().parents[2] / 'guard/guard.py'
REFUSED = ('private', 'npm', 'npm-list')


def load():
    spec = importlib.util.spec_from_file_location('vertrice_guard', GUARD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def nobody_answers():
    """True where Hermes has no one to ask (one-shot, cron, unattended), or
    asks no one (yolo, approvals off): Hermes's own reading of it. Where
    Hermes cannot say (its approval module changed), True: Hermes's prompt
    might approve by itself in yolo, so private paths and npm are refused."""
    try:
        from tools import approval, approval_context
        _, cli, gateway, ask = approval._presence()
        off = approval._yolo_active() or approval_context._get_approval_mode() == 'off'
        return off or not (cli or gateway or ask)
    except Exception:
        return True


def pre_tool_call(tool_name='', args=None, **_):
    try:
        guard = load()
        v = guard.judge(tool_name, args or {}, os.environ.get('TERMINAL_CWD') or os.getcwd())
    except Exception as error:
        return {'action': 'block', 'message': f'The agent guard could not run ({error!r}); ask the user to fix it.'}
    kind = v['verdict']
    if kind == 'allow':
        return None
    if nobody_answers():
        return {'action': 'block', 'message': v['reason']} if kind in REFUSED else None
    target = v['target']
    if kind == 'outside' and not os.path.isdir(target):
        target = os.path.dirname(target)  # an answer for the session covers the directory, as in Pi
    return {'action': 'approve', 'message': v['question'], 'rule_key': f'vertrice-guard:{kind}:{target}'}


def register(ctx):
    ctx.register_hook('pre_tool_call', pre_tool_call)
