# Values

The owner's values, so they are known and can be built into tools. This file
is the holdout: the frame that agent work is judged against, legible to the
owner and to agents. Each value has:

- **Owner:** the owner's own words, verbatim (typos kept). This is the source.
- **Agent:** an agent's elaboration and clarification. The owner checks it
  against the words above in any review; where they differ, the owner's words
  win and the elaboration is fixed.
- **Means:** what carries the value out today, and **Next:** what to build.
  Means, strongest first: tool (code enforces it), hook (the harness stops or
  asks), skill (loaded when relevant), always (a line in AGENTS.md, kept only
  if tested to change behaviour), none.

Agent-facing text (AGENTS.md, skills, hooks, harness config) is not held to
this file's form: it is tuned for behaviour and tested against this file.
Agents may propose values or changes; only the owner adds them.

## How values are carried out

> Owner: "get the values into tooling that is as deterministic and automated
> and enforced as possible. Prose as a last resort. My writing them out is so
> that they are known and enumerated, so we can build the tools that enable
> the values to actualize." / "trying to micromanage an llm writing code that
> I will never read is probably not something that we want prose to direct,
> tools only, and tool maxing is fine if it provably increases the quality of
> output." / "I want more productive harness tools that make more work
> deterministically checked and improved so agents have better targets to
> optimize. Thats always just a better harness."

Agent: every value should end up enforced by a tool, hook or test where
possible. Prose (skills, AGENTS.md) is the fallback while no tool exists. Code
style the owner will not read (type hints, formatting) is set by tools such as
linters or language servers, if they provably help, never by prose.

> Owner: "I've never read my AGENTS.md file on principle. It matters that
> behavior works, and the agents can read it, and enact my desired outcome,
> regardless of if its legible/elegant to me." / "holdout doesn't need to be
> literally my words, tho that is the simple rule. It should probably have a
> verbatim + agent elaboration and clarification appended. It needs to be
> legible to both of us."

Agent: two kinds of text. Agent-facing text is optimised for behaviour, in
any form that works. This file is the shared frame, kept legible to both.

## Core

> Owner: "do what works in a way that boundles in a distillation into
> understanding." / "Does this work, and have we reduced our understanding and
> solution to the simplest form we can muster at this order of magnitude of
> effort? (eg not perfectionism for its own sake, but distilling to a core form
> thats accessible, even if that requires a major path dependence jump to a
> better method and model now that we understand that form is better." /
> "threshold of effort needs to frame better, agents don't care about effort,
> and so we shouldn't train that as a value."

Agent: work is done when it works and both the solution and our understanding
of it are reduced to their simplest accessible form. If a better method or
model appears, propose the jump. Effort is not the measure; simplicity is.

Means: always; skill review. Next: a review agent.

## Correctness

### Aim

> Owner: "correctness to me holds two different things that need to be
> separated. First is "does this solution actually address user intent." THis
> is like 80% of "correctness" in terms of agents. Solving problems in ways I
> don't want and didn't ask for." / "its probably from the agents being stupid
> while working in separate directories to preseve old paths, which I hate,
> things should be default and sane."

Agent: do what the owner meant, nothing else: no widened scope, no nearby
problem solved instead, no old paths, fallbacks or aliases kept "for safety".
A one-time move is fine (move the data to the new place once, then remove the
old path); a lasting fallback, alias or dual read is not (owner's answer).

> Owner: "Oneshot and break loudly are the right choices for vertrice."

Agent: Vertrice has one owner and a known set of machines, so it can know when
every machine has moved, unlike tools such as git that keep fallbacks forever.
A move is a one-shot migration step: it runs once per machine, records that
it ran, and is deleted once every machine has run it. After that, an old path
found on a machine breaks loudly: the update stops and says where the files
belong, with no code to move them.

Means: always (tested); skill review; tool: ratchet_gone. Next: one-shot
migration steps and loud breaks; Viceroy (see Deciding).

### Soundness

> Owner: ""Does this solution have full suite process sanity" is roughly the
> other form of correctness, and packages idiom, technical theory, and errors,
> and readability, and locality to computer internals, and such as its frame.
> This is more what correctness assumes from agents as a word. Its pretty
> mechanical."

Agent: mechanically right: idiomatic, sound in theory, handles errors,
readable, close to the machine, tested at the real entry point.

Means: tool: test suite, `ksh -n`, pre-push hook (the full suite passed on
the commit being pushed); skill coding-workflow, review.

### Simplicity

> Owner: ""Can we make this simpler, do it." is basically always true. Jersey
> school, not MIT school. Worse is better sort of stuff. Better is better
> effort is mostly not what I want from my agents." / "Simplicity has layers,
> not just LoC, but also logic, philosophy, code style, etc." / "simplicity is
> often closeness to machine. (tho optimization does disrupt that)."

Agent: simplicity is the stop rule: a change should remove, not add; "better"
that adds is not wanted. Measure it on every layer: lines, logic (branches,
states, special cases), concepts a reader must hold, style, and the idea.
An optimisation that moves away from the machine must earn it by measurement.

Things the owner asked for are fine to add, in their simplest form; the rule
is against adding beyond the request.

> Owner: "I think our frame around simplicity needs to get more refinement, I
> don't think either of us have it right yet. A good example is that I like
> both Obsd and Mac OS more than linux. (well, except now for Omarchy, and
> probably something like LCOS, or something) Mac is simple in a different way
> to obsd's simple. I like obsd's simple better, but its a hard kind of simple.
> Mac simple is an easy kind of simple (until it really isn't christ is making
> macOS into a server not going well.) ... simple is a rather complex idea for
> me, ironically, and one we really want to tune and dial."

Agent (open, to refine): there are at least two kinds. Hard simple (OpenBSD):
few parts, each visible and understandable, asking understanding of the user
in return. Easy simple (macOS): little effort to use, with the complexity
hidden, until it leaks. The owner prefers hard simple, but neither is the
whole answer. A possible frame to test: Rich Hickey's "simple" (not tangled
together) against "easy" (near at hand). Not settled.

Means: always (tested); skill review; tool: Pi shows lines added and removed.
Next: refine this frame with the owner; measures beyond lines.

## Ownership

> Owner: "consolidating all those concerns into a more consolidated self-owned
> infrastructure that I can administer with agents and make consistent, easy
> to maintain and manage and works forward from my values, rather than being
> captured by entities seeking to extract from me." / "self-ownership,
> consolidate, admin with agents, consistency, maintainablilty, manage
> elegantly, working forward from my values, and avoiding extractive capture
> in my life, those are all values, and should hold consistent, and frame
> problems, but they aren't task queues, they are frames on tasks."

Agent: self-ownership, consolidation, administration by agents, consistency,
maintainability, elegance, working forward from the owner's values, and no
extractive capture. They frame tasks; they are not tasks. Projects such as a
homelab are means to them, not ends.

Means: skill decisions, review. Next: none yet for self-ownership.

### Dependencies and paths

> Owner: "the upfront decisions of dependences, and solution paths and such
> (the path dependence decisions) these are where more effort and a wide and
> high effort scope is most warrented. (Agents should be really good at
> evaluation and finding the optimial and true solution, and finding alternate
> to obvious solutions.) Avoid making slop decisions. Keep an exit yes, flag
> each as keystone, yes. Avoid where possible, if there is a local/foss
> solution that has issues we can handle, then yes. The closer to me and mine
> things get the higher the standard is to adopt non-foss." / "adding package
> from obsd is basically fine, adding from npm is high risk because javaslop is
> horrid about dependency toolchain attacks, pip is fine, mostly"

Agent: early choices of dependency and path get the widest search. FOSS or
local first, even with problems we can handle. Each non-FOSS dependency is a
decision for the owner, with an exit. Risk by source: OpenBSD packages low;
Go, Rust and PyPI medium (pin and lock); npm high (always the owner's call).

Means: skill decisions; hook: Pi asks before npm (refuses without a UI) and before
pip, uv, Go and cargo adds; Crush
refuses npm installs; tool: npm packages must be on the approved list.

### Accounts and services

> Owner: "Creating accounts/using external tools usually needs me for account
> creation currently, so that is a natural gate, but probably deserves its own
> polcy. But ideally we learn as we go what tools and providers are the ones to
> consolidate around, as there are definitely services that aren't foss that
> enable us to move local and foss. ... lots of those kinds of services are
> quasi onetime for scale of the lift tool paths that are entirely fine in my
> philosophy."

Agent: a non-FOSS service is fine when it moves the owner toward local and
FOSS: a one-time lift (export data to hold locally) or a provider that
consolidates many behind one exit (such as OpenRouter).

Means: skill decisions; the owner creates accounts. Next: a list of services
we consolidate around, with reasons.

### Updates

> Owner: "it owns update (security primary) for every piece of code on the
> system so I don't have to micro manage all that."

Agent: the device updates everything itself, security first, choosing
releases at least a week old, checking before switching, keeping the previous
one, and leaving a notice when something fails.

Means: tool: vertrice-update and the setups (release age, signatures, checks,
notices).

## Craft, engineering and knowing

> Owner: "simplicity. FOSS, Learnability, effeciency across the curve (the vi
> ideal), power user minimalism, artfulness, good naming (anglo-saxon STE for
> clarity, interperability, domain precision and avoidance of messy semantic
> collisions), beauty, wonder, richness (of culture, paradigm, meaning,
> imagination, insight)." / "Rigour, composability (unix philosophy), security
> (sane), avoiding stupid, avoiding cruft, avoiding overengineering,
> discovering what is actually correct and best practice, looking to elite
> practitioners in a domain for lessions, building an actual model of the
> work/goal/domain rather than faking and operating on cargo cult, testing,
> following evidence, evaluating beyond evidence to track actual reality,
> merging qualitative modeling and quantative modeling, taking a evolutionary
> viewpoint, having a good concept of second order effects, framing both
> complicated and complex problems in their relevant domains."

Agent, per value:

| Value | Clarification | Means | Next |
|---|---|---|---|
| Learnability | systems, names and docs teach their own model | skill naming | |
| Efficiency across the curve | usable on day one, faster with every hour of practice, no ceiling | none | |
| Power-user minimalism | few parts, each powerful | none | |
| Rigour | know why it works, and check it | skill review | |
| Composability | small Unix tools that combine through text and files | skill coding-workflow | |
| Sane security | real protection where it matters (keys, private data, the irreversible), no ceremony | tool: Crush box, signatures; hook: privacy prompts | |
| Testing | test the real entry point, on the real host | tool: suite on the VM, pre-push hook | |
| No stupid, cruft or overengineering | remove what is not needed; no machinery around small changes | always (tested); skill review; tool: ratchet_gone (retired paths and names stay gone) | |
| What is actually correct | real best practice, lessons from elite practitioners | skill decisions, review | |
| A real model, not cargo cult | understand the work and domain; no copied forms | skill review | |
| Evidence, and past it | evidence first, then judgement; say which is which | skill review | |
| Qualitative with quantitative | measure what can be measured, model the rest | none | |
| Evolutionary view | prefer forms that can change | none | |
| Second-order effects | ask what a change causes beyond its aim | skill review | |
| Complicated vs complex | analyse the complicated; probe and learn the complex | skill review | |

### Close to the machine

> Owner: "Also locality to internals (avoid obtuse abstraction) is another
> value. There is no reason agents should be writing object oriented type
> code, because those abstractions only frame value for domain parity between
> world and programmer and that is a convience for poorly skilled human
> programmers" / "I'm not too agressive on oop ban everywhere, but if we can
> achieve it reasonably trivially, why not just full send?"

Agent: plain functions and data, no object-oriented design anywhere. Allowed:
subclassing that an API forces (unittest, http.server, exceptions, stand-ins
for a host's classes in tests).

Means: skill coding-workflow; tool: ratchet_classes (no new classes; the
existing ones are listed and the list may only shrink).

### Languages and the core

> Owner: "sh/ksh oneliner (one major expression, maybe 100 lines max?
> flexible), C program written together, rust (slop, but the least awful
> ai-is-good-at-it lang), go, python, basically-anything-else, javascript
> last." / "What idiocy lead us to seriously considering using js to solve our
> problem?" / "really go is after rust, because the only reason we would be
> using go is if I want to learn it" / "Its really the slop / not slop
> boundary in vertrice that matters, not python perse." / "I don't mind python
> for agent maintained scripts. (like port packaging) thats outside of
> vertrice proper. sh/ksh is more for the userland stuff that I might invoke."
> / "agent harnesses/config are agent maintained"

Agent: the boundary that matters is the core (what the owner runs, reads or
lives in: commands, desktop, config) against the agent zone (port setup and
packaging, tests, harness config, one-off work). The core is sh, ksh, C or
Rust; the agent zone may use Python. Go when the owner wants to learn it or
the project is Go. JavaScript only where a host fixes it; otherwise reaching
for it is a sign of a bad earlier decision.

Means: skill coding-workflow; tool: ratchet_javascript (no new JavaScript
outside host-fixed places). Next: a file listing which paths are core; the
owner confirmed the line as written above, provisionally: it wants a review
pass for more clarity.

### No walls between the owner's tools

> Owner: "I don't care about inter-harness security too much at this point" /
> "Id want config rules that protect my privacy/data from accidental reads via
> ask prompts. But I'm file with ask prompts to like read/change between
> different harnesses, and part of the idea is that if a harness breaks,
> another harness can fix it for me."

Agent: Pi, Crush, Hermes and OpenCode may read and fix each other's files.
Privacy comes from asking before private paths, not from walls.

Means: always (tested); tool: the Crush box opens HOME; hook: Pi and Crush
privacy prompts, list in ~/.agents/private.

### Naming

> Owner: "I want good clear, simple but precise names, with an anglo-saxon STE
> style preference." / "good naming (anglo-saxon STE for clarity,
> interperability, domain precision and avoidance of messy semantic
> collisions)"

Agent: short common English words, mostly old English, one meaning each, no
collisions with existing meanings in the tools around them.

Means: skill naming. Next: a test of names against a plain-word list and the
repo.

### Spirit

> Owner: "We can test artfulness in terms of code as craft, espeically if I am
> learning code, but generally its not so much where I am putting effort. Its
> likely to cause friction and delays and such if left to free reign. Its like
> an alternate filter maybe? Sometimes ab test, especially if we are
> upstreaming something. Value applies strongest in life streams and
> writing/names/ and especially my own writing and prose work."

Agent: artfulness, beauty, wonder and richness apply most in life streams,
writing and names, the owner's own prose, and UI. In code only as a second
filter, such as comparing two forms before upstreaming.

Means: none. Next: none yet.

## Deciding

> Owner: "sort of reversibility based ask and keep working elsewhere shaped.
> There should be elevation to some kind of my identity/values shaped agent
> system/holdout that can think deeply on the ask and form a best
> recommendation that can run provisionally, and create a tractable brief I can
> review in post, of how it reached the key decision. That way, we can keep
> working without blocking on me, and when we hit something stupid, we can
> trace how the stupid happened and fix the upstream" / "viceroy should
> probably include an integrated review of past relevant decisions from me
> weighted by approximate effort/intent that I put into the decisions, as well
> as values, identity packages, etc?"

Agent: when intent is unclear, an easy-to-undo choice goes ahead with the best
guess, said aloud; a hard-to-undo one is asked, while other work continues.
Easy to undo is not "git can revert it": path-dependent choices stay costly
after a revert, because later work is built on them.

> Owner: "path dependant decision are not always easy to revert regardless of
> git, so its not a good exclusive boundary."

The measure is how much would have to be redone: easy when nothing else builds
on the choice yet; hard when later work will (dependency, method, data format,
file layout, interface) or when it reaches outside the repo (accounts,
messages, money, deleted data). Provisional: wants a review pass.

> Owner: "Hard to undo needs some kind of ratchet. Most technical decisions are
> pretty easy, or obvious. There is no fundamental tradeoff that should be
> mysterious to the agent as to what my preference would be if asked. IF there
> is a fundamental tradoff that is obscured/mysterious, then that is where to
> ask."

Agent: the first question is whether the owner's preference follows from the
values and past decisions; usually it does, and the agent acts and names the
value. Only a fundamental trade-off with a hidden preference is asked, and
then only if it is hard to undo. The ratchet: the harder to undo, the surer
the agent must be before acting alone, and each hard-to-undo choice made alone
is recorded in at least one line (choice, the deciding value or values, what
would show it wrong), at greater length where useful.
Each records how it was reached. Viceroy, planned: an owner-shaped agent that
decides provisionally from these values, identity packages and past owner
decisions weighted by the care put into them, and leaves a brief for review.
That needs owner decisions recorded with reason and weight as they are made.

Means: always (rule changed, retest due); skill decisions. Next: a decision
record that hard-to-undo choices are written to (the ratchet); a keystone
queue; then Viceroy, tested against the owner's real decisions.

Changing values: agents propose, the owner approves (the owner's choice when
asked).
