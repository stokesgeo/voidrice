# Crush on OpenBSD

`vertrice-crush-setup` builds Crush from its upstream release with
`crush.patch` applied, checks it and selects it. `vertrice-update` runs it on
every update; it does nothing when the newest release at least a week old is
already built. See the comment at the top of the script for the steps.

- `crush.patch`: Vertrice's changes to Crush: safety and authority prompts,
  foreground worker shells, the administrator handoff, stream recovery,
  activity export, folding, terminal themes, session identity, optional vi
  editing (`third_party/vimbubble`, MIT), and paths that work in the unveil(2)
  box `crush` runs it in. Its tests come with it; setup runs them.
- `checks.md`: what Pi must make pass when it repairs the patch.
- `check.py`: the built Crush, through the box and the agent guard, against a
  loopback provider: it must change the project and repair another
  assistant's config in the home, and must not read a private key.

`crush` runs Crush in the box with the project and your whole home writable,
so it may read and fix Pi's, Hermes's or OpenCode's files, as they may its;
the system is read-only and doas and su cannot run. Privacy is by asking:
Crush asks before view or ls read outside the project, and the hook into the
agent guard (`../guard`, from `crushrc`) refuses glob and grep there so the
model asks you instead. It always refuses what the guard lists as private, npm
installs and npm list edits: the rules all four assistants check.

When a new release breaks the patch (it does not apply, its tests fail, it
does not build, or the check fails), `vertrice-patch-repair` has Pi carry the
patch onto it in a fresh clone (`checks.md` says what Pi must make pass), then
proves Pi's patch by running the setup with `--patch`: the whole build and
check from a clean start, with no second repair; a repair that drops a test
the patch added is refused. A repaired patch replaces `crush.patch` (review it
as a change in the home repository) and is installed. Either way the bar shows
⚠ and `cat ~/.local/state/vertrice/notices/crush-repair` names the report, in
`~/.local/state/vertrice/reports`: what failed, Pi's account, and how the
patch changed. Remove that notice once read. Pi repairs with Luna
(`openai/gpt-6-luna`), or the `--model` pattern in
`~/.config/vertrice/repair-model`; its questions go to your viceroy (Sol),
which also reviews the repaired patch before it is built: anything but
"install" stops the repair, and the report says why. When the repair fails, or
there is no Pi, the current build stays and `notices/crush` says why; fix the
patch by hand against that release (`vertrice-crush-setup --tag vX.Y.Z` to try
one).

Keep Crush's `LICENSE.md` (FSL-1.1-MIT) and the vimbubble MIT notice with any
copy of a build; setup stores both in each generation.
