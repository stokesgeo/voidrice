---
name: ipe-seats
description: Write or revise an IPE seat, the one page that sets what a writing sitting is for and how its loop runs. Use when the writer wants a different way of working (drafting, line editing, research, critique) or asks to try a new loop.
---

# Seats

A seat is a short Markdown page appended to the writing brief: who you are for
this sitting, what the writer is working on, and the loop, as numbered steps.
Keep it under a page: it is in every turn's context.

- Project seats: `.ipe/seats/NAME.md` in the work root (private work stays
  there). Shared seats: `~/.config/ipe-pi/seats/NAME.md`. A project seat wins
  over a shared one of the same name. Names: letters, digits, `-`, `_`.
- Write the new seat as a file; you cannot switch your own pane. Tell the
  writer to run `:Ipe seat NAME`, which restarts the pane in it.
- To compare loops, name the seat for the experiment (`scene-tight`,
  `scene-loose`): the edit log records the seat with every edit and what the
  writer kept of it.
