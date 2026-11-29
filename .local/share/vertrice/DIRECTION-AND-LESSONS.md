# Vertrice: direction, delivered work and lessons

Historical record through the OpenBSD source closeout, November 2026.

This records the reasoning behind the work, not authoritative current policy.
It distinguishes stated values, implementation choices and unfinished experiments.
Repository references below are relative to the repository root.
The source baseline for this account is public commit `e71c64e8`.
Later changes may supersede individual implementation details.

## Purpose and values

The stated aim was a coherent, polished OpenBSD working environment.
The working name for its style is **Hardened Plaintext**:
small understandable tools, inspectable files, native facilities where they fit,
agent-usable command lines, readable source and sensible security boundaries.

The owner explicitly valued simplicity, clarity, readability, inspectability,
maintainability, idiom and correctness over elaborate theoretical durability.
Common tasks should have direct paths and understandable failures.
Dependency choices should be examined rather than adopted blindly.
Meaningful choices should expose concrete benefits, costs and alternatives.

Those values do not imply terminal-only work or minimum line count at any cost.
Rendered documents and graphical readers remain useful inspection surfaces.
A short caller hiding substantial machinery is not necessarily simple.
A clean failure is preferable only when partial work cannot damage data or safety.

A recurring interpretation was to treat plain files as durable interfaces.
That is a synthesis of the work, not a separately established universal rule.
Native mechanisms were a preference, not a ban on purposeful helpers or patches.
External maintenance was preferred where it met the actual need.
Local customization remained reasonable when its benefit justified upkeep.

## Documents: replace the burden, not rebuild the suite

Document work began with ordinary reading, writing, rendering and file targeting.
The goal was not to reconstruct an office suite from many smaller applications.
Agent-compatible command lines were the default for expected tasks.
Broad compatibility with every received format was not the initial finish line.

The resulting prose workflow keeps source editable and rendering explicit.
Markdown and roff-family tools cover ordinary prose and deliberate typesetting.
Pandoc provides useful foreign-document import and export capabilities.
Readers provide inspection without making a large authoring suite mandatory.

DOCX and ODT imports create derivatives while preserving their originals.
Clean reading and review annotations are distinct operations.
Neither operation promises faithful layout or a complete office-document round trip.
Public implementation: `.local/bin/openbsd/docimport`.
Related regression coverage: `.local/share/vertrice/tests/cases/docimport.sh`.

Small concrete defects mattered: bare filenames should compile correctly,
heading hierarchy should not force numbered headings, and preview should target
an intended adjacent artifact rather than an ambiguous recursive basename match.
These were useful corrections, not reasons to build a new publishing framework.
Public entrypoints: `.local/bin/compiler` and `.local/bin/opout`.

Spreadsheet work exposed a harder boundary between inspection and calculation.
Saved formula results can be stale or missing; reading them is not recalculation.
Flattening a workbook does not preserve its formulas, sheets or model semantics.
A single-grid destination cannot silently stand in for a multi-sheet workbook.

Historical probes found that attractive short pipelines could lose cell text,
misread quoting or reinterpret data as expressions.
An available converter's format support also did not establish the required
export direction or justify its dependency cost.
These findings argued against a superficially simple but misleading conversion.

Openpyxl was selected after comparison, but a finished importer was not established.
The proposed foothold was honest values/text import with safe serialization,
preserved coordinates and explicit formula/cache limitations.
Generic formula migration and calculation remained separate work.
Current review scope: `.local/share/vertrice/FUTURE-WORK.md`, section 7.

## Desktop and native fit

Desktop work favored the native window-manager model over mechanically copying
an inherited binding scheme and explaining away its mismatches.
Useful inherited conventions could remain where they still served the workflow.
The lesson was to reconcile mechanisms, not choose between total imitation
and a wholesale rewrite.

Search and first-master tiling became bounded source features.
They were not presented as arbitrary display-topology support.
Physical application mixes and fresh-login behavior remain separate checks.
Public tiling test notes: `.local/share/vertrice/tests/cwm-autotile/README.md`.

Fleet work grew from recovery and navigation needs, not a scheduling-platform goal.
The important defect was visible switching stutter and unreliable selection state.
Changes elsewhere did not count as success while that experience stayed broken.
Controlled reproduction and actual switching evidence were more useful than
adding coordination machinery around an unusable interface.

Hardware-key research reinforced the same discipline.
A keymap entry is not evidence that a physical combination reaches the application.
Firmware actions, kernel events and graphical keypresses are different boundaries.
Existing native actions should not be duplicated by speculative polling or daemons.
Deferred physical work stayed deferred rather than becoming an automatic retry.

## Coding guidance: behavior before instruction volume

Earlier model and idiom experiments sought a practical way to produce work
consistent with the project's values, not merely a longer instruction document.
The intended model included principles, concrete examples, exceptions and tests
of whether guidance improved actual results.

Some scaffolding did not outperform the comparison condition.
Strong tool-execution results did not establish general coding competence.
Easy held-out tasks, model-specific policy failures and untested privileged paths
limited what could honestly be concluded.
These negative results remain useful; they are not reasons to publish a scorecard.

Examples used to construct guidance are not independent evaluation cases.
A hook firing proves loading or execution, not judgment.
Fewer prompts can mean less friction, or unauthorized action.
A smaller patch can be clearer, or merely move complexity out of view.
Evaluation needs ordinary work, counterexamples and displaced costs.

The current public workflow favors scoped changes and actual-entrypoint checks.
Review should challenge the approach as well as the patch.
Review counts and temporary trial conventions are working methods, not owner values.
They should change when concrete evidence shows wasted effort or missed faults.
Public reference: `.config/crush/skills/coding-workflow/SKILL.md`.

## Delivery and qualification boundaries

The release accumulated desktop and document workflows, portable agent support,
a shared agent home, search and tiling, and focused runtime/tool integrations.
The final closeout also preserved an optional retained-artifact handoff and
specifications for worthwhile future work.
This was broader than the final finishing campaign alone.

Shell tooling moved toward explicit pinned inputs and a new candidate output,
rather than resetting a development checkout or silently acquiring a toolchain.
Native dialect behavior and real language-server interactions received checks.
Those checks did not establish a full upstream-suite or clean-machine pass.
Public contract: `.local/share/vertrice/shell-lsp-oksh/README.md`.

Pi terminal recovery moved from a wrapper that reset whenever stdout was a TTY
into the parsed interactive TUI boundary, keeping machine-output modes free of that reset.
Native loader and PTY checks strengthened the evidence beyond extracted fixtures.
Physical emulator history, complete onboarding and deployment remained distinct.
An abandoned history-clearing workaround was not revived to satisfy stale tests.

Crush worker integration made profile selection explicit and retained distinct
permission contracts rather than silently borrowing a personal evaluation profile.
Configured state, loaded runtime state and observed behavior remained separate.
Public worker contract: `.local/share/vertrice/crush/README.md`.

Hermes reached bounded native functional coverage, including tools, persistence,
timeouts and cancellation recovery, while retaining a failed whole-invocation
timing predicate. A working native tool deadline did not make total CLI latency green.
Public support boundary: `.local/share/openbsd/hermes/SUPPORT.md`.

OpenCode's optional handoff preserves an exact retained artifact's use contract.
It is not a clean-machine builder, maintained updater or runtime redistribution.
Public scope: `.local/share/vertrice/experiments/opencode-openbsd/SUPPORT.md`.

Across these integrations, tests found real source faults and real fixture faults.
Correcting a false fixture assumption required evidence, not weakening assertions
until a run passed. Synthetic success never established provider, physical-desktop
or complete fresh-install acceptance.

## What remains worth carrying

Source delivery is not live adoption, and public Git is not a complete backup.
Dirty source, native dependency closures and recovery evidence may exist separately.
Safe migration needs explicit overlap handling and independently checked recovery.

A conversation identifier does not prove that an attached client remains alive.
Coordination records should preserve uncertainty rather than invent exclusivity.
Old task ownership and old plans do not automatically become new assignments.

Useful follow-on areas already have twelve public review specifications:
`.local/share/vertrice/FUTURE-WORK.md`.
They cover adoption, identity, maintenance, scanning, mail, an offline content pilot,
spreadsheets, file tools, application updates, optional session interfaces,
guidance experiments and hardware acceptance.
They preserve needs and exclusions, not implementation or deployment authority.

The lasting lesson is to choose a useful finite outcome, use established mechanisms,
check the boundary the user actually experiences, and preserve honest limits.
Keep failed hypotheses and rejected alternatives alongside successful delivery.
That history makes the next small decision better without making history policy.
