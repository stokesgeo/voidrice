# Agent guard

One set of rules for all four assistants: `rules` (dependency installs and
npm dependency lists) and the private paths in `private` (Vertrice's) and
your own `~/.agents/private` (untracked: add to it there), checked by
`guard.py`. It guards against an assistant's mistakes; it is not a
sandbox: paths and commands are matched as text.

What each assistant does with a verdict, and how it calls `guard.py`:

- Pi: the `guards.ts` extension runs `guard.py` on every tool call and asks
  you (private every time; outside the project once, or for the directory
  this session). In print mode, which cannot ask, it refuses private paths,
  npm installs and npm list edits, and allows the rest.
- Crush: `crushrc` adds `guard.py --crush` as a PreToolUse hook. A hook
  cannot ask, so it refuses private paths, npm installs and npm list edits
  (even in yolo mode and `crush run`), and glob and grep outside the
  project, with a reason, and the model asks you. Crush itself asks before
  view, ls, edits and other commands.
- OpenCode: the `opencode` launcher sets `OPENCODE_CONFIG_CONTENT` to
  `guard.py --opencode`, the same rules as OpenCode permissions, made fresh
  at each start: private paths refused (an ask answered Always would stop
  asking); npm and other installs, npm list edits and files outside the
  project asked about.
- Hermes: the `vertrice-guard` plugin (`../hermes/guard`, which
  `vertrice-hermes-setup` links and enables) runs `judge()` in its
  `pre_tool_call` hook and sends each call it flags to Hermes's approval
  prompt. Where nobody can answer, or approvals are off (yolo), it refuses
  private paths, npm installs and npm list edits, and allows the rest.

Pi's subagents with tools load `guards.ts` too, in print mode: private
paths and npm are refused there. Hermes's patch tool names its files inside
the patch; each is judged as a write.

If the guard cannot run, Pi and Hermes refuse the call, and Crush and
OpenCode do not start (their launchers run it first). Where Hermes cannot
say whether anyone answers, the plugin refuses private paths and npm.
