---
name: coding-workflow
description: Load before changing code, scripts or executable configuration. Choose a small sound change and verify its actual entrypoint.
user-invocable: true
---
# Code changes

Read the current source and local changes. Identify the outcome, constraints and
the smallest sound change before editing; no change is an option. For a clear
fix, proceed; for an ambiguity that changes scope, ask instead of choosing.
Use established native interfaces before new dependencies or abstractions.
Stay close to the machine: plain functions and data, no object-oriented style
(follow it only where an existing codebase already uses it). Prefer small Unix
tools that combine through text and files.

Language, in order of preference: sh/ksh for one main job in up to about 100
lines; C for programs written together with the owner; Rust; Go when the
owner wants to learn it or the project is already Go (such as Crush).

Vertrice has a boundary that matters more than language. The core is what the
owner runs, reads or lives in: commands, desktop, config, status blocks. It is
held to the full standard and written in sh, ksh, C or Rust. The agent zone is
what agents maintain for the owner: port setup and packaging, checks, tests,
harness config (Pi, Crush and the others, AGENTS.md, skills), one-off work. Python is fine there, and the bar is that it works, is tested
and stays out of the core's way. Do not let agent-zone code leak into the core. Where the
host fixes the language (Pi extensions are TypeScript), use it. Otherwise
JavaScript is not an option: if a problem seems to need it, stop and ask what
earlier decision led there, and whether that decision should change.

Build a working slice and test the affected entrypoint immediately. Reproduce
bugs where practical. Check errors, interruption and recovery in proportion to
risk, using synthetic secrets and throwaway state, never live credentials or
private data. After repeated failed fixes, reassess the assumptions. Measure
before claiming a performance improvement.

Review the result against the request: remove unnecessary state and
indirection, keep unrelated behaviour, prefer readable code. For consequential
changes get a fresh reviewer when available, giving it the question and the
artifact, not a defence. Fix what it finds and rerun the affected tests.

Report the changed paths, the checks that ran and their results, and what failed,
was skipped or is untested. Keep source edits apart from live installation:
editing a checkout installs nothing. Record a useful correction briefly where
you work, not as a new process or reporting system.
