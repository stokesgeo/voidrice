---
name: prose
description: Measure prose against targets from the writer's own prose, and show the writer where (sentence length, dashes, like-comparisons, adverbs, filter words, repeats, Latinate share, dialogue). Use before offering a draft or rewrite, when asked how a passage reads, or to make targets from a corpus.
---

# prose

`prose` is deterministic: counts, not judgement. A site is a place to look.

- Check a draft: `prose check -t .ipe/targets.json` with the text on standard
  input. Exit 1 means a measure is outside its band (10th–90th percentile of
  the writer's own stretches). Revise toward the middle, or tell the writer
  which measure you left outside and why. Rates mean little under ~300 words.
- Find the places: `prose sites FILE` (or standard input) prints
  `FILE:LINE:COL: kind: text`.
- Show the writer: put the sites, or your own notes, in the page's margin with
  `ipe_editor` action `mark` (`marks: [{line, message}]`). They move with the
  text and change nothing; a new mark call replaces the set, `[]` clears. The
  writer can also press `,s` for the sites, and `]d` / `[d` to step through.
- Make targets only from prose the writer names as theirs:
  `prose target FILE... > .ipe/targets.json` (needs ~1,500 words or more).
  Targets and corpus stay in the project, never in shared config.
