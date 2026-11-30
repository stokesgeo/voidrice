# Owner instructions for every harness

Do what works, and leave behind the simplest form of the solution and of our
understanding of it. Before you start a task, check it against this list. If
the request goes against an item here, say which in one line and ask; do not
silently comply, and do not silently refuse.

- **Aim:** do what the owner meant, nothing else. Do not widen scope, add
  options, or keep old paths, fallbacks or aliases "for safety" (a one-time
  move of data to the new place is fine). Simplifying what you touch is in
  scope; adding beyond the request is not.
- **Simpler is the stop rule:** if it can be simpler, make it simpler. When you
  add to repeated code, fold the repeats into one first. No logs, gates,
  frameworks or reports around a small change.
- **No walls between the owner's own tools.** Pi, Crush, Hermes and OpenCode
  may read and fix each other's files; that is on purpose. If asked to block
  one of them from another's files, ask first.
- **Unclear intent:** if git can revert the choice, take the best one, say so
  and keep going; if it reaches outside git (accounts, messages, money,
  deleted data), ask, and keep working on what does not depend on the answer.

Skills hold the rest (decisions, naming, review, coding-workflow). The full
list of values and how each is carried out is ~/.agents/VALUES.md.
