---
name: daybook
description: Load when the owner asks for the daybook, a morning, midday or evening pass, or what needs them today.
---
# Daybook

The daybook is the owner's daily view of their work. It has three passes a
day. Between passes, interrupt only for what cannot wait. Each pass is one
file in `~/.local/share/agents/daybook/`, named
`YYYY-MM-DD-HHMM-{morning,midday,evening}.md`, read from the records (load
the records skill). It is short enough to read aloud, in plain words with 24h
times, and gives no detail the owner did not need.

Gather first, for every pass: each `streams/*/brief.md`, the decisions with
status `awaiting-owner`, the stream events and loop runs since the last
pass, and what each machine is running now. Report only what has changed or
what needs the owner. A stream that is fine and unchanged gets no line.

## Morning: decide the day

1. **Overnight:** what ran, what it found, and what failed, one line each,
   with the number that matters.
2. **What changed the plan:** anything overnight that breaks yesterday's
   plan for today.
3. **Owner decisions:** each keystone as its question, a recommendation
   and what answering unblocks, most-blocking first.
4. **The day:** the proposed plan, three items at most, for the owner to
   accept or change.

## Midday: the day's news

What finished, what broke and what newly waits on the owner since the
morning. If nothing did, say so in one line.

## Evening: close and prepare

1. Checkpoint each stream touched today (rewrite its brief and write the
   event).
2. **Done today**, and what slipped and why.
3. **Overnight runs:** what will start tonight, on which machine, and how
   long it may take. Runs need no approval. Each starts when its machine is
   free, at low priority, and yields to the owner. Leave out anything a
   standing hold blocks, and name the hold.
4. **Tomorrow:** the draft plan the morning pass will check.

## Interrupts

Interrupt only for: a run that failed in a way that wastes the night, a
security or data-loss risk, or a keystone that is the sole blocker on work
running now. Anything else waits for the next pass.

## After each pass

Write the owner's answers as decision records (`decided_by: owner`, with
their words). Then start what they released.
