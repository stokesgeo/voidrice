---
name: self-maintain
description: Change Pi's own extensions, skills, themes or instructions in ~/.config/pi.
---
# Changing Pi's own resources

Vertrice keeps Pi's extensions, skills, themes and AGENTS.md in ~/.config/pi,
where Pi loads them, tracked by the home repository (the shell's `config`
command). Edit them there; `config diff` shows the change.

After editing, test the changed extension (`pi -e ./path.ts --print "..."` in a
scratch directory), then run /reload, or start a new session, to load it.
context/manifest.json lists the context files `context_search` reads, with
their hashes: after changing one, run
`node ~/.config/pi/context-index.mjs ~/.config/pi`, then again with `--check`.
Never copy settings.json or auth.json from the repository over your own.
