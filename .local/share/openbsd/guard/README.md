# Agent guard

One set of rules for all four assistants: `rules` (dependency installs and
npm dependency lists) and your `~/.agents/private` (private paths), checked
by `guard.py`. It guards against an assistant's mistakes; it is not a
sandbox: paths and commands are matched as text.

What each assistant does with a verdict, and how it calls `guard.py`:

- Pi: the `guards.ts` extension runs `guard.py` on every tool call and asks
  you (private every time; outside the project once, or for the directory
  this session). In print mode, which cannot ask, it refuses private paths,
  npm installs and npm list edits, and allows the rest.
