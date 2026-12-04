# Agent guard

One set of rules for all four assistants: `rules` (dependency installs and
npm dependency lists) and your `~/.agents/private` (private paths), checked
by `guard.py`. It guards against an assistant's mistakes; it is not a
sandbox: paths and commands are matched as text.

What each assistant does with a verdict, and how it calls `guard.py`:
