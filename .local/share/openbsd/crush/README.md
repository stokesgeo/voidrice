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
- `known-good`: the release the patch is known to apply to and pass on. A first
  install falls back to it.
- `check.py`: the built Crush, through the box, against a loopback provider: it
  must change the project and not read a secret beside it.

When a new release breaks the patch, setup keeps the current build and the bar
shows ⚠; `cat ~/.local/state/vertrice/notices/crush` says what failed. Fix the patch
against that release (`vertrice-crush-setup --tag vX.Y.Z` to try one), then
update `known-good`.

Keep Crush's `LICENSE.md` (FSL-1.1-MIT) and the vimbubble MIT notice with any
copy of a build; setup stores both in each generation.
