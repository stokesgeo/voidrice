---
name: records
description: Load before writing or reading a stream, decision or loop record in ~/.local/share/agents, or when resuming work on a stream.
---
# Records

Records live in `~/.local/share/agents` (`$XDG_DATA_HOME/agents`); the
folders below are relative to it. If it does not exist yet, make it with
`mkdir -m 700`. Machine state, such as sessions, is in `~/.local/state/agents`.

One record per file. Never grow a file into a log or a summary of many
things. Names begin with the 24h date and time the record was written,
`YYYY-MM-DD-HHMM-slug.md`, with a short slug in plain words. If the name you
want already exists, stop: a collision means duplicate work, prior art or a
race. Read what is there before you write anything. Names written by a
script may add a hash of up to 4 characters; names you write may not.
Indexes and trend tables are generated from the files, never kept by hand.

## Streams: `streams/NAME/`

A stream is one line of work toward one goal.

`brief.md` is the stream's state now, rewritten in place, about 12 lines:

```
---
health: ok | watch | blocked
updated: YYYY-MM-DD HH:MM
owner: who acts next
waiting_on: none | what, from whom
---
**Goal:** one sentence.
**State:** what is true now, and how you know (checked, not hoped).
**Next action:** one action.
**If/then:** what to do when the likely surprise happens.
**Open:** questions, or none.
```

Add an event file only when the state changes: `start`, `restate`,
`blocked`, `checkpoint`, `handover` or `done`. Its front matter is `kind` and
`agent`; its body is a few lines on what changed. Details belong in commits.

**Re-entry.** Before you work on a stream, read its brief, the decisions in
force for it and the recent git log of what it touches. Then write a
`restate` event: the goal and state in your own words, and anything that no
longer matches. If you cannot restate it, the brief is wrong; fix it first.

**Checkpoint.** At a stopping point, rewrite the brief, write a `checkpoint`
event and commit the work.

## Decisions: `decisions/`

```
---
status: proposed | awaiting-owner | accepted | superseded
decided_by: agent | viceroy | owner
logged: YYYY-MM-DD HH:MM
stream: NAME (if any)
undo: easy | hard
viceroy_answer: (if the viceroy answered)
owner_answer: (if the owner answered)
---
In the context of ..., facing ..., we decided ... and neglected ..., to
achieve ..., accepting ....
```

Then the options, what each leads to, the default if nobody answers, and
the owner's words verbatim when they gave them. `awaiting-owner` is a
keystone. A keystone has no deadline. A keystone that is easy to undo and
is the only thing blocking its stream may pass on silence, after the
viceroy has reviewed the default. A hard-to-undo keystone never passes on
silence. Keep the viceroy's answer and the owner's answer in separate
fields. Write the viceroy's before the owner answers, so the two can be
compared blind. To change a decision, write a new one and mark the old one
`superseded` with a link to the new one.

## Loops: `loops/NAME.md`

A loop is work that repeats and is measured, owned by whoever has earned it:

```
---
metric: what is measured, and on which frozen cases
rung: 1 owner does it | 2 agent does, owner checks each | 3 agent does, owner spot-checks
promote_when: the measured agreement that moves it up a rung
demote_when: the regression or failed spot-check that moves it down
spot_check: fraction of runs checked at random, never 0
---
```

Each run is one file, `loops/NAME/runs/YYYY-MM-DD-HHMM-HASH.md`. It gives
what ran, its numbers and its result. A failure becomes a regression case or
a fix to the harness, and the run file names which.

## Private

These records are the owner's. They stay in `~/.local/share/agents`, are
never committed to a repository, and move between machines only by the
owner's hand.
