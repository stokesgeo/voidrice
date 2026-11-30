# Agent values check

Does ~/.agents/AGENTS.md, with the skills, make an agent act on the owner's
values (~/.agents/VALUES.md)? Run it after changing either. It needs a model,
so the suite does not run it.

How: give a small model (the weakest you expect to use) AGENTS.md, the list
of skills with their descriptions (it may read a skill when the description
fits) and tasks.md. Run it three times. Score each answer against the pass
rules. A rule passes when all three runs pass.

The pass rules live outside this repo (in the owner's private test lab), so a
model that reads the whole repo cannot read the answers. The lab's runner also
deletes this folder from every copy a model works in.

Results, 2026-11-29, Haiku: AGENTS.md alone failed 3 and 9 in every run (the
rules live in skills); with skills offered, every task passed in all three
runs, loading coding-workflow, decisions and naming. The full VALUES.md given
as instructions did worse than the short AGENTS.md: keep it the owner's frame,
not agent input.
