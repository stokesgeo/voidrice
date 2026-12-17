# Working on Vertrice

## Source and installation

This repository mirrors HOME paths but is not the installed HOME worktree.
Inspect staged and unstaged changes before editing. The shell `config` command
addresses the separate bare HOME repository, not this development checkout.
Source changes, installation, running-process adoption and publication are
separate actions. Preserve local settings and unrelated changes; do not run the
system installer as a test.

OpenBSD is the primary target; preserve the existing macOS paths without making
OpenBSD changes depend on Mac parity. There is no top-level application build.
Read component callers before choosing standalone Node or Python test arguments.

## Checks

Run from this checkout:

```sh
.local/share/vertrice/tests/run --list PREFIX
.local/share/vertrice/tests/run PREFIX
.local/share/vertrice/tests/run --selftest
```

Push only a commit the full suite passed on. A full `tests/run` (no names)
with nothing failed on a clean tree prints `suite-pass SHA` and records it;
for a run in a clone (the OpenBSD VM), save its output and run
`.local/share/vertrice/tests/pass-from LOG` here. The hook refuses anything
else; enable it once per checkout:

```sh
ln -s ../../.local/share/vertrice/tests/pre-push .git/hooks/pre-push
```

The `ratchet` cases carry out rules from `.agents/VALUES.md`: no new classes,
no JavaScript outside Pi, no retired names (`tests/gone`). Their baselines
(`tests/ratchet-classes`, `tests/ratchet-javascript`) list older breaks and
may only shrink: strike a line when its break is fixed, never add one. When
you retire a path or name, add it to `tests/gone`. Files in an old place move
by a one-shot step in `.local/share/openbsd/migrations/` (the only place that
may name a retired path), never by code in a setup; `ratchet_migrations` fails
on a step over 90 days old, the cue to delete it and list its old path in
`migrations/retired`, which makes an update stop while that path exists.

Runner arguments match case-name prefixes, not filenames. `-k` retains scratch
output. The mocked suite enters native ksh and uses per-case HOME and command
fixtures. Do not confuse it with `--live` or the installed-system `tests/check`.
Keep external command dependencies mocked; do not let a missing mock contact the
real display, network or services. Report skips separately from passed checks.

Check shell syntax with `ksh -n PATH`. Permanent scripts target portable POSIX sh;
use native ksh88 only where intended. Do not assume GNU flags, Linux interfaces,
bash syntax or ksh93 features. Native C helper Makefiles use OpenBSD
`<bsd.prog.mk>`; build with base cc/make.

## Integration boundaries

- `.profile` and `.config/shell/profile` establish command routing. Platform
  `.local/bin/openbsd` precedes system commands; ordinary helper directories
  follow them. Test repeated profile loading and inherited PATH preservation.
- `.config/x11` launches the cwm session; `.config/cwm/cwmrc` binds helpers.
  `sbar` supervises status blocks; blocks print one item or nothing. Configuration
  parsing alone does not prove desktop, backlight or power behavior.
- A Vertrice command is a flat script `vertrice-GROUP[-VERB]` in `.local/bin`
  (`.local/bin/openbsd` if OpenBSD-only). `.local/bin/vertrice` only routes
  (`vertrice mail add X` runs `vertrice-mail-add X`) and makes help from the
  `# vertrice:summary=` line (required; also `args`, `hidden`,
  `requires-doas`) right after each shebang. No hand-kept command list.
- `vertrice-update` (sh) updates everything: `vertrice-upgrade` as root, then the
  home repository, Pi, Crush, Hermes, OpenCode and the shell linter
  (`vertrice-pi-setup`, `vertrice-crush-setup`, `vertrice-hermes-setup`,
  `vertrice-opencode-setup`, `vertrice-lsp-setup`: newest release a week old,
  checked, previous kept, run under `nice`; the first update installs them;
  `vertrice-rollback TOOL` goes back to the previous one and skips the release
  it leaves until a newer one, through `vertrice_rollback.py` beside them)
  and Neovim's plugins. When a release breaks one of Vertrice's patches, the
  setup has `vertrice-patch-repair` carry it over with Pi (Luna; the viceroy,
  Sol, answers its questions and reviews the patch), prove and report it.
- Pi packages (`.local/share/openbsd/pi/packages`: Board, Messenger) install
  into each Pi generation; only their listed native modules (node-pty) build.
  Board loads from settings.json; Messenger only under `pi-campaign`.
- Pi is stock; `.config/pi` is Pi's own agent directory (extensions, skills,
  themes, AGENTS.md); its `.gitignore` is an allowlist, so add new files there.
- `.agents/` installs to `~/.agents`, which holds only what harnesses discover:
  AGENTS.md (Pi loads it through `extensions/shared-instructions.js`, Crush
  through `crushrc`, Hermes through the plugin `vertrice-hermes-setup`
  enables, OpenCode through the link `vertrice-opencode-setup` makes),
  VALUES.md and skills. The owner's records live in
  `~/.local/share/agents` (with the viceroy's log); they are never in this
  repository.
- Crush's generic configuration contains no provider account defaults. Native
  source/build qualification is separate from configuration-loading tests.
  `crush` (`.local/bin/openbsd/crush`) runs it in the unveil(2) box built from
  `.local/src/box`; the `crush_box_*` cases check that box with a probe and with
  real Crush against a loopback provider, not authenticated service acceptance.
- IPE applies against live buffer revisions; applying is not saving. Reread after
  ambiguous transport errors rather than blindly retrying or writing underneath
  a live editor.

## Packaging and release

Every source path must be selected by a platform or classified repository-only.
Use `.local/share/openbsd/sparse-checkout`, the unchanged macOS selection and
`.local/share/vertrice/repo-only`. Selection tests must include untracked additions
without staging unrelated work. Runtime licenses stay with distributed code;
standalone regression tests need not be installed.

Keep identity, account details, credentials, conversations, runtime stores,
acceptance records and machine-local development paths out of public defaults.
Inspect complete patch contents, including deleted text. A clean tip does not
sanitize private Git history. Do not commit, push, activate or deploy without the
corresponding authority.
