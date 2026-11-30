# Values

The owner's values, listed so they can be built into tools. This is the
starting line, not the end: each value should be carried out by the most
deterministic means we can build, and by prose only as a last resort.

This file is written for the owner, in words that make sense to them. It is
the frame that agent work is judged against: a holdout that keeps the owner
and agents aligned. Everything agents read (AGENTS.md, skills, hooks, harness
config) is agent-maintained and tuned for behaviour, not for the owner to
read; it may take any form that works, and is tested against this file.

Means, strongest first:

- **tool**: enforced by code: a setup check, harness hook, test, lint or
  install gate. It happens whether or not an agent remembers.
- **hook**: a harness hook that stops or asks at the moment it matters.
- **skill**: guidance in ~/.agents/skills, loaded when the task calls for it.
- **always**: a line in ~/.agents/AGENTS.md, read every session. Kept only for
  lines tested to change agent behaviour.
- **none**: known, not yet carried out by anything.

Prose does not direct the style of code the owner will not read (type hints,
formatting and the like). Tools may: a linter, formatter or language server in
the harness is welcome when it provably improves the output. The aim is always
a better harness: more of the work checked and improved by deterministic
tools, so agents have clear targets to meet.

Agents may propose values or new means; only the owner adds them here.

## Core

| Value | Means today | Next |
|---|---|---|
| Do what works, and leave the simplest form of the solution and of our understanding of it | always; skill review | review agent |

## Correctness

| Value | Means today | Next |
|---|---|---|
| Aim: do what the owner meant, nothing else | always (tested); skill review | Viceroy: provisional decisions with briefs |
| Soundness: idiom, theory, errors, readability, tests | tool: test suite, `ksh -n`; skill coding-workflow, review | git pre-push hook: suite must pass |
| Simplicity is the stop rule: a change removes, not adds; it has layers (lines, logic, concepts, style, idea) | always (tested); skill review; tool: Pi shows lines added and removed (changes.ts), a first layer | measures for the other layers |

## Ownership

| Value | Means today | Next |
|---|---|---|
| Self-ownership: infrastructure the owner owns and understands | none | |
| Consolidation: fewer tools, one way to do each thing | skill review | |
| No extractive capture; keep an exit | skill decisions | dependency gate (below) |
| FOSS first; bar rises closer to the owner and family | skill decisions | dependency gate (below) |
| Work forward from values, not vendor defaults | skill decisions | |
| Widest search for dependency and path choices; no slop decisions | skill decisions | |
| Dependency risk by source: OpenBSD packages low; Go, Rust, PyPI medium (pin and lock); npm high | skill decisions; hook: Pi dependencies.ts asks before npm installs and npm list edits (refused headless) and pip outside a venv; Crush dependency-hook refuses npm installs; tool: suite fails on an npm package missing from npm-approved | |
| Accounts and services: fine when they move toward local and FOSS (one-time lifts, consolidating providers) | skill decisions; the owner creates accounts | a list of services we consolidate around, with reasons |
| Updates: security first, the device owns them | tool: vertrice-update, 7-day release age, npm signatures, checks before switching, notices | |

## Craft

| Value | Means today | Next |
|---|---|---|
| Simplicity, consistency, maintainability, elegance | skill review | |
| Power-user minimalism | none | |
| Efficient across the learning curve (the vi ideal) | none | |
| Learnability: systems, names and docs that teach their own model | skill naming | |

## Engineering

| Value | Means today | Next |
|---|---|---|
| Rigour | skill review | |
| Composability: small Unix tools, plain text and files | skill coding-workflow | |
| Language order: sh/ksh, C (with the owner), Rust, Go (to learn it, or Go projects), the core (what the owner runs, reads or lives in) in sh, ksh, C or Rust; the agent zone (port setup, packaging, tests, one-off work) may use Python; JavaScript only where the host fixes it, otherwise a sign of a bad earlier decision | skill coding-workflow | Python policy (to decide); test: new .js/.ts outside host-fixed places fails |
| Close to the machine; no object-oriented style | skill coding-workflow | lint: new `class` in Vertrice's own code fails a test |
| Sane security: real protection where it matters, no ceremony | tool: Crush box, Pi and Crush privacy hooks, signature checks | |
| No walls between the owner's own tools | always (tested); tool: Crush box opens HOME | |
| Privacy by asking before private paths | hook: Pi privacy.ts, Crush privacy-hook, list in ~/.agents/private | |
| Testing at the real entry point, on the real host | tool: test suite on the VM; skill coding-workflow | |
| Avoid stupid, cruft and overengineering | always (tested, in part); skill review | test: no references to removed paths |

## Knowing

| Value | Means today | Next |
|---|---|---|
| Find what is actually correct and best practice; learn from the best practitioners | skill decisions, review | |
| Build a real model, not cargo cult | skill review | |
| Follow evidence, and reason past it; say which is which | skill review | |
| Merge qualitative and quantitative models | none | |
| Evolutionary view: prefer forms that can change | none | |
| Mind second-order effects | skill review | |
| Frame complicated and complex problems in their domains | skill review | |

## Naming

| Value | Means today | Next |
|---|---|---|
| Plain names, STE style: clear, interoperable, domain-precise, no collisions | skill naming | test: names checked against a plain-word list and the repo for collisions |

## Spirit

| Value | Means today | Next |
|---|---|---|
| Artfulness, beauty, wonder, richness of culture, paradigm, meaning, imagination and insight | none | strongest in life streams, writing and names, and the owner's own prose; also UI and visuals; in code only as a second filter |

## Deciding

| Value | Means today | Next |
|---|---|---|
| Unclear intent: decide by how easy it is to undo; say how you chose | always (tested); skill decisions | |
| Raise only keystones: plain question, value at stake, trade-off, options, recommendation | skill decisions | keystone queue |
| Owner decisions recorded with reason and weight | none | decision record; Viceroy reads it, weighted by the care the owner put in |
| Viceroy: an owner-shaped agent decides provisionally when the owner is away, from values, identity packages and weighted past decisions, and leaves a brief | none | design and test against the owner's real decisions |
