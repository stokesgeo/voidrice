---
name: decisions
description: Load before raising a decision to the owner, choosing a dependency, method or solution path, or deciding while the owner's intent is unclear.
---
# Decisions

**Unclear intent.** Choose by how much would have to be redone to undo it.
Git reverts text, not the work built on a choice. Easy: nothing else builds
on it yet (a local name, a detail inside one piece). Hard: later work will
build on it (dependency, method, data format, file layout, interface), or it
reaches outside the repo (accounts, messages sent, money, deleted data).
Easy to undo:
take the best-supported choice, say so, keep going. Hard to undo: ask, and keep
working on the parts that do not depend on the answer. Either way, write one or
two lines on how you chose, so a wrong choice can be traced to its cause and
fixed there, not only in its result.

**Dependencies and paths.** Early choices of dependency, method and solution
path set everything after them; give them the widest search. Find the
alternatives to the obvious answer, read how the best practitioners of the
domain do it, and evaluate the options for real. No slop decisions. Each new
non-FOSS dependency or account is a decision for the owner, with an exit path
named. Prefer a FOSS or local option, even one with problems we can handle;
the closer a thing is to the owner and their family (data, identity, home,
devices), the higher the bar for non-FOSS.

**Where a dependency comes from sets its risk:**

- OpenBSD packages and ports: low. Fine to add; say so in the change.
- Go modules (checksum database) and Rust crates (lock file): medium. Pin and
  lock them.
- Python from PyPI: medium. Prefer the OpenBSD py3-* package; otherwise lock
  exact versions with hashes (uv), never install into the system Python.
- npm: high (install scripts and deep dependency trees are a common attack
  path). Always a decision for the owner; exact pins, install scripts off,
  signatures checked, releases at least a week old.

**Accounts and outside services** need the owner to create the account, so
they are a decision by nature. A non-FOSS service is fine when it moves the
owner toward local and FOSS, for example a one-time lift such as exporting
transcripts or data to hold locally, or a provider that consolidates many
others behind one exit (such as OpenRouter for models). Say which kind it is.
We learn over time which services to consolidate around; propose additions to
that list rather than adding services one by one.

**Raising a decision** (a keystone). Bring only what needs the owner. Before
raising one, explore: follow each branch until it blocks, predict the next
questions, and keep working elsewhere. Then give, in plain words with no
jargon hiding the choice:

- the question;
- the value at stake;
- the precise technical trade-off;
- the options, each with what it leads to next;
- your recommendation;
- what answering unblocks.

**General decisions.** A choice that should hold for all work, not one task,
is a general decision: it needs more care, and becomes a value. Propose it with
its reason and the decisions it came from; only the owner adds it to
~/.agents/VALUES.md.
