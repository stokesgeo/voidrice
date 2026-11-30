---
name: review
description: Load when reviewing work (your own before calling it done, or another agent's), or when asked whether a change is right.
---
# Review

Ask three questions, and keep them apart:

1. **Aim:** does it do what the owner meant? Not a nearby problem, not more
   than asked, no old paths or fallbacks kept "for safety". Judge against the
   request and its context, not against the code.
2. **Soundness:** is it mechanically right? Idiom, theory, error handling,
   readability, closeness to the machine, and a test of the real entry point.
3. **Distillation:** have the solution and our understanding of it been
   reduced to the simplest form we can find? Simplicity has layers: lines of
   code are a good start, but also count the logic (branches, states, special
   cases), the concepts a reader must hold, the style, and the idea behind it.
   Simpler is often closer to the machine; optimisation can pull away from
   that, so an optimisation must earn its distance with a measurement.
   If a change can be simpler on any layer, say how. If the work shows a different method or model is simpler, propose the
   jump; "already built this way" is not a reason to stay.

Then check how it was reached:

- What model of the work is this built on? Is it real, or copied form (cargo
  cult)?
- What evidence supports it, and where is it judgement past the evidence?
- What would change the conclusion?
- What does it cause beyond its aim (second-order effects)?
- Is the problem complicated (analyse it) or complex (probe and learn)? Was it
  treated as the right kind?

Report what you found, worst first, each with the fix. Say plainly when there
is nothing to fix.
