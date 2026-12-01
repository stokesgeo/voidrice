# Hermes on OpenBSD

`vertrice-hermes-setup` builds Hermes (NousResearch hermes-agent) from its upstream
release with `hermes.patch` applied, checks it and selects it. `vertrice-update`
runs it when Hermes is installed; it does nothing when the newest release at
least a week old is already built. Hermes is optional: install its packages
with `pkg_add -l pkglist.extra` first.

The build is upstream's own: `uv sync --frozen` from the release's `uv.lock` into
a venv that also sees the system's Python packages. A locked package that
OpenBSD packages at the same version comes from the package (`py3-cryptography`
carries the LibreSSL fix its sdist lacks); the rest come from the lock.

- `hermes.patch`: Hermes's gateway starts unsupervised on OpenBSD (it knows no
  service manager here), and the browser tool keeps Chromium's profile and
  runtime directories where Chromium's unveil(2) lets it write.
- `known-good`: the release the patch is known to apply to and pass on.
- `check.py`: the built Hermes answers a loopback provider in one-shot mode
  and sees `~/.agents`.
- `agents/`: the `agents-md` plugin, which puts `~/.agents/AGENTS.md` in
  each new session's system prompt (Hermes reads AGENTS.md only per project).
  Hermes drops a plugin section over 4000 characters, so a longer file is cut
  there with a pointer to the rest.

Every run of the setup also lets Hermes see what every harness sees: it adds
`~/.agents/skills` to `skills.external_dirs`, links `agents/` into
`~/.hermes/plugins` and adds it to `plugins.enabled`, with Hermes's own
`config get` and `config set` (not `plugins enable`, which first installs
Hermes's own uv, and that has no OpenBSD build). Your other settings, skills
and plugins stay as they are.
A running gateway picks this up when it restarts.

`hermes update` runs the setup. Hermes keeps its settings, sign-in and sessions
in `~/.hermes`. When a new release breaks the patch, the build in use stays and
the bar shows ⚠; `cat ~/.local/state/vertrice/notices/hermes` says what failed.
