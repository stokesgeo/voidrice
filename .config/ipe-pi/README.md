# IPE for Pi

Isolated terminal Neovim seat (`NVIM_APPNAME=ipe-pi`). `ipe-pi FILE` opens
the page and Pi together; run from the intended work root. Ordinary nvim
is unchanged. No plugins, npm additions, Mac launchers or hub services.

## The editor

`init.lua` makes a separate Neovim for prose; it shares nothing with the
ordinary nvim but the leader (`,`) and `,o` for spelling.

- Soft wrap at word ends (`wrap`, `linebreak`, `breakindent`), no line
  numbers: a paragraph is one long line. `j`/`k` move by screen line; with a
  count (`3j`) by real lines.
- Spelling in US English, off until `,o`; `K` looks the word up with `dict`.
- Safety: persistent undo and swap on; no autowrite, modelines or exrc (a
  page cannot run code). `durability.lua` snapshots modified pages to a
  backup lane on idle, a timer and leaving, never saving the page itself.
- The status line: file, the keys being learned now, line and column.

Every action is a verb of `:Ipe` (or `:ipe`; Tab completes; `:Ipe` alone opens
the guide) and a key after the leader:

| Key | `:Ipe` | Does |
|---|---|---|
| `,p` | `pi` | Pi pane, with the current line (visual: the selected lines) |
| `,s` | `sites` | `prose` sites in the page as hints; again clears. `]d`/`[d` step |
| `,n` | `note [TEXT]` | a note to the mechanic: what got in the way |
| `,m` | `mechanic` | the mechanic's pane |
| `,b` | `backup` | snapshot modified pages now; `:Ipe backup-path` shows where |
| `,?` | `guide` | the key guide |
| `,o` | | spelling on/off |
| | `seat NAME` | restart the Pi pane in another seat |

## The key guide

`lua/ipe/guide.lua` teaches Neovim for writing, from `i`/`u`/`w` through
sentence and paragraph objects (`cis`, `dap`) to spelling and the IPE's keys.
It watches the keys you type (counts only, never text): a lesson is yours
after 12 uses on two days, or when you press Enter on it in the guide (Enter
again: learning again). The first three open lessons show in the status
line. A slow habit (`llllll`, `jjjjjj`, `xxxxx`, backspacing a word) moves the
lesson that replaces it to the front, with one hint at most every five
minutes. Lessons you or Pi add (`KEYS<TAB>what`, one per line in
`~/.local/share/ipe-pi/guide-lessons`) come first. State:
`~/.local/share/ipe-pi/guide.json`.

## Writing pane, seats, skills and mechanic

The writing Pi runs as `pi --no-context-files --no-skills --system-prompt
writing.md --append-system-prompt SEAT --skill skills [--skill .ipe/skills]`:
Pi's tools and Vertrice's extensions, but no AGENTS.md (the shared one
included), discovered skills or coding prompt. `writing.md` is the standing
brief (context kept small, wide reading handed to subagents, the live-buffer
rules); a seat is one page saying what this sitting is for and how its loop
runs. `ipe-pi -s NAME` picks one (default `companion`) from the project's
`.ipe/seats/NAME.md`, then `seats/NAME.md` here; `:Ipe seat NAME` restarts
the pane in another. Private seats belong in the project, never here.

Skills are the agent's side of the tools, each only a name and a line in
context until Pi uses it: `prose` (measure drafts, mark sites, make targets),
`ipe-seats` (write a seat for a new loop), `ipe-keys` (answer "how do I..."
with keys and add the lesson to the guide). Writing skills go beside them, as
`skills/NAME/SKILL.md`, or in the project's `.ipe/skills/` when private; both
load explicitly, nothing else does. Pi's `ipe_editor` action `mark` puts
notes in the page's margin at lines: they move with the text, change nothing,
and the next set replaces them.

`,n` writes a note to `~/.local/share/ipe-pi/friction`; the writing Pi
writes there too (`$IPE_FRICTION`). Each edit Pi applies is marked in the
buffer; when the buffer is written, one JSON line per edit goes to
`~/.local/share/ipe-pi/edits.jsonl`: seat, model, the text before, what Pi
proposed and what the writer kept. A failed log line warns and never stops
the write. `,m` shows the mechanic: a second, ordinary Pi in home with
`mechanic.md`, the notes, the log and the guide's counts, and no editor
identity, so it cannot touch the page.

## Connection

`,p` captures the current whole line (visual mode: selected whole lines)
and reveals/hides the retained Pi terminal. Closing the editor window invalidates the seat; no fallback editor
is discovered. A hidden live terminal is reused; an exited one is restarted.

Pi's `ipe_editor` reads live lines, revision, cursor, syntactic heading and
captured selection (including freshness). Apply uses exact before-text and
the read revision, validates all ranges before mutation, and makes one undo
block. Apply never saves. Save explicitly writes the entire dirty buffer.
The argv transport checks the host's `getconf ARG_MAX`, including inherited
environment, pointers and POSIX xargs' 2048-byte reserve (Linux also has a
32-page per-string limit). Oversized requests and spawn failures report
not executed; split large edits into revision-checked requests. This is a
transport limit, not a smaller fixed text/schema limit. On other RPC failure
the outcome may be unknown: reread, never blindly retry or
write the disk underneath the live buffer. Socket/identity are inherited
only; they are selection guards, not a sandbox against same-user processes.
The revision-bound diff compares disk bytes with LF editor text; it is not
an encoding/fileformat conversion or a disk-change concurrency token.

Named loaded mutation targets must resolve inside the launch root. Locked
scene rows above the whole-line `[EDIT]` marker refuse. The marker itself
is editable, matching existing IPE semantics; this is not persistent access
control. Initial locked frontmatter without a marker locks every row.

`:Ipe backup` and the idle/timer/leave backup lane never save working files.
`:Ipe backup-path` names the snapshot and append-only diff log. Open a snapshot
in another buffer to review/recover, then deliberately write the chosen
working file. There is no automatic restore or overwrite. Private launcher
umask protects newly created backups; existing destination permissions are
not repaired. Swap and persistent undo remain on.

Backup keys now use `v3-` plus native SHA-256 of the absolute path: fixed-size,
collision-resistant, not mathematically injective. The existing log header
retains the original path. Old unversioned and intermediate `v2-` snapshots
and logs are left in place, never deleted, renamed, overwritten or used as a
baseline. Unversioned slash-to-percent keys can belong to multiple paths;
do not infer ownership from those names alone. Review old contents/history
manually before choosing a recovery target. New logs start against the working
file, not old recovery data. Keys no longer grow with path length, keeping
snapshot and temporary basenames below OpenBSD's 255-byte filename limit.
Snapshot write and close failures preserve the previous snapshot, report an error and
leave the tick retryable. Log write/close failures also report errors and
leave the tick retryable, but an append can already be partial and a successful
snapshot is not rolled back; the next diff uses that snapshot as its baseline.

## Shared source

Original imports from `~/.config/nvim-ipe/lua/` inspected 2026-11-09:

- `ipe/delegated_edit.lua`: SHA256 `fc37013d786cfe604ec6a2c6fa4fd90b7a5bf5b3db5a35b3ad11defc3aa029c6`.
- `durability.lua`: SHA256 `15320b90563c752f0e9cf54c1d3fbe5a7c2faf57f6fa6bb360627a020ef22e34`.

`delegated_edit.lua` remains byte-exact. The local durability copy now checks
write/close failures, uses versioned keys and corrects force/baseline comments.

`ipe/pi.lua` owns only identity, root/lock guard, context and native terminal
transport/presentation. Locked predicate extracted from `ipe/editline.lua`
190–214. Heading lookup uses the existing whole-line uppercase convention;
scene/index metadata and the large actions/provider stack are not imported.

## Limits

Unnamed buffers can be read, not edited/backed up through this binding.
Revision hashes lines and EOL, not encoding, fileformat, changedtick or disk
mtime. Backup snapshots normalize to LF plus final newline; they are not
byte-perfect recovery for other formats. No fsync, multi-editor backup
coordination or log-success guarantee. No automatic pane reflow, session
restoration, cross-device synchronization or Mac/hub connection. Ordinary
Pi disk/shell tools still exist: this adapter grants no privilege reduction.
