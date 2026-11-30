---
name: naming
description: Load before naming a command, file, function, option or UI label, or writing user-facing text (messages, docs, help).
---
# Naming and words

Good names are part of the design. Use plain English in the style of
Simplified Technical English (STE):

- short, common words, mostly old English (`list`, `show`, `wait`, `keep`),
  not Latinate or marketing words (`orchestrate`, `leverage`, `utilize`);
- one meaning per word, kept the same everywhere; do not reuse a word that
  already means something else in Pi, Crush, OpenBSD or Unix;
- precise in the domain: a name says what the thing is or does, not how it
  feels;
- names that work across tools: lower case, no spaces, no clever spelling.

Before choosing, list two or three candidates and pick the plainest one that is
still exact. Check the repo for a collision (`git grep -w NAME`).

User-facing text follows the same rules: short sentences, active voice, one
instruction per sentence. Text and names should also be good to read: clear
first, then with some life in them, never cute.
