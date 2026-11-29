# Harness notes

Each harness keeps its own settings, sign-in and session database. These notes
say what reaches the shared home today and what is still to be checked in the
real harness. Isolated native qualification is separate from production launch,
provider acceptance and a fresh installation. Merge settings into what
you have; never replace an owner's existing configuration.

Skills in `~/.agents/skills` are owner data: adopt them through the harness's
own skill discovery after review. Declare `VERTRICE_SESSION_PID` only when the
actual task tool receives a verified long-lived session process. A separate
server may not inherit an attached client's environment; never substitute a
server PID for client liveness (see [Tasks](../templates/tasks/README.md)).

## Pi (1.6.0)

New Vertrice Pi builds use `~/.agents` for tasks and `~/.agents/sessions/pi`
for sessions; an explicit `--session-dir` or environment setting still wins,
and this default outranks a saved `sessionDir` setting. Crew, Pi's separate
campaign mode, keeps its own roots and does not load the shared extensions. Older stores are not migrated:
the work widget names them once per session, with the command to reopen old
sessions. An existing build picks up the shared task home only if it loads
this work extension. `shared-instructions.mjs` appends `~/.agents/AGENTS.md`
to the prompt once per process; `/shared-home` shows the file and its SHA-256.

To check: run `sh .local/share/vertrice/tests/run agents_ pi_work pi_self select`,
then `adapters/pi/native-loader-smoke.mjs` with the installed 1.6.0 package
directory (it exits 77 without one). In a freshly built generation, confirm
the owner text appears once in the prompt, a missing file falls back cleanly,
an exact-ID session restart works, the CLI and `work_task` see the same task,
and Crew stays separate. Activating a build needs its own approval.

`node .local/share/vertrice/tests/agents-native-pi.mjs /absolute/path/to/pi-package`
qualifies actual native loader/Jiti, shared skill discovery/read, task/CLI
interoperability and second-process exact-ID SDK persistence in disposable
profiles. It does not launch a sealed generation or test providers. Preparing a
new complete generation still requires the assembler's admitted acquisition
inputs; an installed mutated generation is not a pristine input substitute.

## Crush (v0.102.0, commit `c62fa029f743047ab70fcc88cef9029be6c5beff`)

`.config/crush/crushrc` keeps the baseline settings and adds
`$HOME/.agents/AGENTS.md` alongside the native context paths. Native Crush also
discovers `~/.agents/skills` unless `CRUSH_SKILLS_DIR` overrides global discovery.
The optional `templates/skills/durable-work` skill can be copied there after
review; `init` does not activate it or replace harness-specific coding skills.

Run `python3 .local/share/vertrice/tests/agents-crush-continuity.py /absolute/path/to/crush`
to check shared skill advertisement/read and exact native UUID resume with a
synthetic provider. `session list/show --json` distinguishes native UUID from
the short display hash. Use `crush --session UUID` to resume; these checks do
not establish a supported transcript export/import format. Keep the native
session database in place.

`agents-crush-identity.py` qualifies a separate, already-running server. On the
tested v0.102.0 build, hooks receive the native UUID but bash tools do not, and
neither receives a newly attached client's PID environment. Do not wire live
claims to a wrapper-exported client PID or the hook's server parent PID. Until
attached-session liveness is qualified, claims without a declared session
process remain `unchecked`; shared tasks are usable but not exclusively held.

The shipped conditional named hook loads `adapters/crush/session-context.py`
when installed. Run the exact bash command `vertrice-agents --help` to obtain
native ACTOR UUID context. Unrelated commands receive no identity context.
The adapter emits no approval decision, changes no input and executes no task
operation. It does not export identity or prove interactive approval behavior.
`agents-crush-hook-config.py` checks the installed parser, missing/present
adapter, repeated named registration and preservation of existing hook context.

## OpenCode (V2 2.4.2)

To adopt: add `~/.agents/AGENTS.md` to the installed version's instruction
list without replacing existing entries, and add a shared skill path only once
native discovery of it is confirmed. Keep its session database native and
export named sessions into `~/.agents/sessions/opencode`; never copy the live
SQLite file as a backup. To check: the shared text is read exactly once in a
fresh session, owner instructions are kept, one shared skill works, and a
session reopens by ID. Sources: https://opencode.ai/docs/instructions,
https://opencode.ai/docs/skills.

## Hermes (0.23.4)

To adopt: add `~/.agents/skills` through `skills.external_dirs` without
replacing existing entries; a reviewed bootstrap skill may point at
`~/.agents/AGENTS.md`, but loading a pointer does not prove the file was read.
Leave `SOUL.md`, `HERMES_HOME` and Hermes's own memory alone. To check: the
shared instructions are read by a tool call, owner settings are kept, and a
named session exports into `~/.agents/sessions/hermes`. Source:
https://github.com/NousResearch/hermes-agent/tree/v0.23.4.
