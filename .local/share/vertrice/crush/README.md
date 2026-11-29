# Explicit Crush workers

These OpenBSD worker modes supplement the normal Crush launcher. They are not
sandboxes. Current base Vertrice UX remains unchanged.

## Invocation

Set `VERTRICE_CRUSH_PROFILE` to an explicit absolute path to an existing,
trusted, dedicated profile with `home`, `data/crush` and `state` directories.
The launcher requires `data/crush` to exist. It never signs in or copies
credentials. Native Crush may update account/runtime state in that profile.
Review the profile separately; do not publish or archive authentication data.
There is no default personal evaluation profile.

```sh
export VERTRICE_CRUSH_PROFILE=/absolute/trusted/profile
vertrice-crush attended /absolute/workspace job-name
vertrice-crush terminal /absolute/workspace job-name
vertrice-crush unattended /absolute/workspace job-name /absolute/task.txt
vertrice-crush research /absolute/workspace job-name /absolute/task.txt
```

Use `-` for a headless task on stdin. Append `--resume` to reopen an existing
job. JOB accepts letters, digits, underscores and hyphens. Workspaces must
already exist. The launcher rejects executable configuration in the workspace
and its ancestors, writes the selected template as workspace `crush.json`,
and checks its unchanged bytes, workspace, mode and runtime selection before
resuming. Jobs without runtime metadata require inspection, not automatic migration. This is
not race-proof handling of hostile directories. Review workspace contents.

Jobs live under `$HOME/.local/state/vertrice/crush-work/JOB`, with separate
project databases, config, cache, temporary files and skills directories.
Crush runs standalone, with a clean environment and the profile's HOME.
Attended and unattended templates resolve shell-LSP using the original
launcher's `$HOME/.local/bin/shell-lsp-oksh`, exported as
`VERTRICE_CRUSH_SHELL_LSP`. Automatic LSP discovery remains disabled; research
has no LSP configuration. The shell-LSP installation is a separate prerequisite.
No builder runs automatically. A source-owned `shell-check` adapter is copied
into the job's private bin directory and uses the same original-HOME shell-LSP
path. Only that directory is added to the clean PATH, not the user's bin tree.

The default `VERTRICE_CRUSH_RUNTIME=system` retains `/usr/local/bin/crush`.
Explicit `VERTRICE_CRUSH_RUNTIME=packaged` asks the original-HOME
`$HOME/.local/bin/openbsd/crush --print-executable` validator for its selected generation
before creating job state or changing HOME. Invalid or unavailable selections
fail without falling back to system Crush. The default does not consult or
change the packaged selector. Resume requires the same runtime mode; it does
not pin a generation or binary digest. Review binary/database compatibility
before changing a selected generation, even within packaged mode.

## Authority and failure

Attended mode uses native permission prompts, without `--yolo`. Its existing
exemptions include file reads and LSP operations, including LSP mutations; they
are not a read-only policy. Native headless `run` autoapproves independently of
these lists. Research hides shell and file-writing tools, but does not enforce
OS-level read-only access or network confinement. All modes have ordinary user
access to their profile and other readable files. Do not use untrusted tasks
and call this isolation.

The templates retain their existing provider/model identities, per-generation
caps and permission lists. These do not authorize installation, administration,
credential access, deployment or remote delivery. Model compliance is not an
access-control boundary. Account machine configuration can contribute settings;
empty configuration maps do not erase inherited settings.

A per-job lock prevents simultaneous launches. On INT, TERM or HUP the wrapper
signals only its direct child and waits before releasing the lock. It does not
prove descendant termination. Unknown child status retains the lock. Inspect
processes and partial work before removing a stale lock or resuming. Native
stream recovery does not guarantee exactly-once side effects.

Never trial a different Crush binary against live databases. Database migrations
can make executable-only rollback insufficient. Use disposable profiles and
project state for candidate checks. Nothing here installs Crush, replaces a
running process, migrates live state or grants approval.

## Source checks

From the repository root:

```sh
.local/share/vertrice/tests/run crush
```

For an explicit reviewed shell-LSP candidate, run the separate real-interface
fixture (it checks the candidate digest before execution):

```sh
python3 .local/share/vertrice/crush/test-worker-shell.py /absolute/new-evidence \
  --candidate /absolute/reviewed/shell-lsp-oksh --sha256 EXPECTED_SHA256
```

The source-only fixtures use synthetic HOME/profile/database directories,
loopback fake providers and harmless fake executables. They test launch and
resume integrity, cancellation, terminal argv, context and tool exposure, plus
interactive denial behavior. Headless fixtures demonstrate autoapproval, not
interactive approval gates. PTY probes send denials, never approvals. Evidence
contains synthetic prompts and responses; keep real account state out of it.
These checks do not establish real-provider inference, physical terminal or
privileged-terminal acceptance, fresh installation or complete confinement.
