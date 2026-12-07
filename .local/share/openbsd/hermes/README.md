# Hermes on OpenBSD

`vertrice-hermes-setup` builds Hermes (NousResearch hermes-agent) from its upstream
release with `hermes.patch` applied, checks it and selects it. `vertrice-update`
runs it, so the first update installs Hermes; it does nothing when the newest
release at least a week old is already built. Its packages are in `pkglist`.

The build is upstream's own: `uv sync --frozen` from the release's `uv.lock` into
a venv that also sees the system's Python packages. A locked package that
OpenBSD packages at the same version comes from the package (`py3-cryptography`
carries the LibreSSL fix its sdist lacks); the rest come from the lock.

- `hermes.patch`: Hermes's gateway starts unsupervised on OpenBSD (it knows no
  service manager here), and the browser tool keeps Chromium's profile and
  runtime directories where Chromium's unveil(2) lets it write.
- `checks.md`: what Pi must check when it repairs the patch.
- `check.py`: the built Hermes answers a loopback provider in one-shot mode,
  sees `~/.agents`, and its guard keeps a private key from the provider.
- `agents/`: the `agents-md` plugin, which puts `~/.agents/AGENTS.md` in
  each new session's system prompt (Hermes reads AGENTS.md only per project).
  Hermes drops a plugin section over 4000 characters, so a longer file is cut
  there with a pointer to the rest.
- `guard/`: the `vertrice-guard` plugin, the agent guard Pi, Crush and
  OpenCode check too (`../guard`): its `pre_tool_call` hook sends private
  paths, files outside the directory Hermes runs in and dependency installs
  to Hermes's approval prompt, and refuses private paths and npm installs
  where nobody can answer or approvals are off.

Every run of the setup also lets Hermes see what every harness sees: it adds
`~/.agents/skills` to `skills.external_dirs`, links `agents/` and `guard/`
into `~/.hermes/plugins` and adds them to `plugins.enabled`, with Hermes's own
`config get` and `config set` (not `plugins enable`, which first installs
Hermes's own uv, and that has no OpenBSD build). Your other settings, skills
and plugins stay as they are.
A running gateway picks this up when it restarts.

`hermes update` runs the setup. Hermes keeps its settings, sign-in and
sessions in `~/.hermes`. When a new release breaks the patch (it does not
apply, or the patched Hermes fails its check), `vertrice-patch-repair` has Pi
carry the patch onto it in a fresh clone (`checks.md` says what Pi must make
pass), then proves Pi's patch by running the setup with `--patch`: the whole
build and check from a clean start, with no second repair. A repaired patch
replaces `hermes.patch` (review it as a change in the home repository) and is
installed. Either way the bar shows ⚠ and `cat
~/.local/state/vertrice/notices/hermes-repair` names the report, in
`~/.local/state/vertrice/reports`: what failed, Pi's account, and how the
patch changed. Remove that notice once read. Pi repairs with Luna
(`openai/gpt-6-luna`), or the `--model` pattern in
`~/.config/vertrice/repair-model`; its questions go to your viceroy (Sol),
which also reviews the repaired patch before it is built: anything but
"install" stops the repair, and the report says why. When the repair fails, or
there is no Pi, the current build stays and `notices/hermes` says why; fix the
patch by hand against that release (`vertrice-hermes-setup --tag vX.Y.Z` to
try one).