# OpenBSD carryover for future Vertrice review

Status: proposals for future review, not active assignments or approved implementation. This document preserves useful needs after the OpenBSD source-proofing closeout. It is repository-only material, not startup instructions, personal task history or an installation script.

## Review rules

- Begin from current public master and inspect what has already shipped. Reproduce the remaining problem before changing it. Do not import private development history or revive retired runtime families to satisfy an old task description.
- Select a small independently useful slice. Review need, existing native facilities, alternatives including no change, trust boundaries and acceptance before implementation.
- Preserve accepted Pi and Crush base UX. Feature proposals below do not reopen general acceptance or authorize a redesign.
- Source delivery, native qualification, owner acceptance, live adoption and publication are separate outcomes. Use exact supported versions and report failed, skipped and untested checks separately.
- No item grants credentials, model spending, privilege, external disclosure, deployment, destructive cleanup or firmware-writing authority. Use synthetic data until a separately authorized native owner flow is required.
- Keep personal account settings, hardware identity, original firmware dumps, conversations and recovery archives out of public source. A specification preserves a need; it is not a backup of uncommitted source or native artifacts.

## 1. Safe installation adoption and recovery

**Need:** move an existing customized HOME installation to maintained public source without losing settings or recovery access.

**Current boundary:** source checkout, public master, bare HOME index, effective sparse selection and running application generations can differ legitimately. A successful first installation is not a safe migration procedure.

**Smallest next slice:** read-only file-level adoption planning using the existing source-update channel. Classify incoming overlap as unchanged, independently changed, already applied or conflicting; show intended links, modes, selection changes and retained owner overlays. Reuse existing checks rather than rerunning the system installer.

**Accept:** disposable old/new HOME fixtures preserve owner changes, links and private files; conflicting or ambiguous index/selection state refuses before writes. Interruption and retry have an explicit recovery point. Native adoption later verifies the actual launcher/PATH and required restart boundary. Independently read back backups before destructive hardware work.

**Owner review:** destination machine, disk preservation, what local settings remain authoritative, backup location and any actual activation. Never force-checkout HOME or reset private source as migration.

## 2. Shared-agent identity and bounded coordination

**Need:** reliable ownership, small task views and recoverable handoffs across native harnesses.

**Current boundary:** task records are revision checked and shared instructions/skills can be qualified with native synthetic flows. A session UUID identifies a conversation but does not prove that an attached client is alive. A prestarted server PID cannot stand in for a particular client. Refer to `../vertrice-agents/SPEC.md` for the existing open-needs specification; do not create a second task store.

**Smallest next slices:** qualify native client lifecycle transport without emulating liveness; add bounded open/lapsed task selection to the existing CLI if actual store size warrants it; define a dispatch/return record only where native job tools do not already solve resends. Preserve unchecked claims as unchecked.

**Accept:** two clients attached to one server cannot acquire false exclusive ownership through a shared PID. Disconnect, cancellation, restart and exact-ID resume retain truthful claims and revisions. A large disposable store returns bounded consistent views through CLI and supported native adapters. Repeated dispatch cannot silently repeat unknown side effects. Native Pi generation assembly uses complete receipt-bound acquisition inputs and preserves generic/Crew resource separation.

**Non-goals:** identity authentication by a room display name, automatic ownership transfer from old history, broad scheduling infrastructure, or automatic resumption of closed sessions. Owner choices about per-process versus per-session claims remain explicit.

## 3. Native agent maintenance and performance

**Need:** keep supported agent runtimes reconstructible and usable without weakening safety checks.

**Current boundary:** source-owned Pi and Crush preparation and optional Hermes external-runtime support have bounded qualification. Native fixtures do not imply every provider, platform or future version is supported. Optional retained OpenCode handoff is not a clean rebuild or updater.

**Smallest next slices:** qualify a new Pi version against existing transforms before selection; validate actual packaged Crush workers as well as the accepted system route; complete reproducible native Python/toolchain closure where exact retained Hermes artifacts remain host-bound. Keep builds isolated, offline where promised and free of automatic startup installation.

**Hermes latency:** the functional tool, restart/resume, timeout, interrupt, recovery, shutdown and database slice passed, while whole fresh-CLI timeout-flow latency exceeded its inherited 30-second fixture budget. That limitation was accepted for the base integration, not erased from test results. Cold startup and repeated verification remain performance work. Measure the full entrypoint and its phase costs on comparable workloads before changing validation lifecycle, adding cache mechanisms or claiming a speedup.

**Accept:** candidate materialization, exact input/output receipts, native ABI imports, safe child settlement and rollback are checked in disposable state. Update failures preserve selected generations. A database-migrating runtime trial cannot claim rollback from the previous executable alone. Performance comparisons include verification, process startup and cleanup, not only import time.

**Owner review:** supported version changes, artifact trust/admission, acceptable latency and any profile/generation adoption. Dashboard authentication, unsupported managed package routes, optional agent features and real-provider acceptance require their own evidence, not implied parity.

## 4. Security scan throughput and evidence

**Need:** keep dependency qualification complete and predictable without turning routine development into repeated blind full scans.

**Current boundary:** a recursive dependency scan can be dominated by signature loading, file count and content normalization rather than raw byte volume. One serialized fresh attempt completed in about ten minutes after an earlier 30-minute timeout; that does not establish a single cause for the earlier failure. The existing scanner exposes bounded duration settings and distinguishes clean, detected, incomplete and unknown outcomes.

**Smallest next slice:** retain bounded phase timing, signature identity, input inventory and resource evidence in existing acquisition attempts. Serialize expensive probes before changing scanner architecture. Establish what exact unchanged-input reuse the current receipt model already permits; do not invent a new receipt from old logs.

**Accept:** fresh, stale, limit-exceeded, interrupted and timeout fixtures remain distinct; detections and incomplete coverage never become clean. Any batching, parallelism, daemon route or receipt-reuse proposal proves equal file and container coverage, identical detection/freshness policy, complete failure aggregation and unchanged before/after inventory. Measure controlled throughput and memory costs.

**Non-goals:** disabling normalization, archives or signatures, excluding dependency files to obtain green results, silently raising defaults, or treating scan success as proof of malware absence.

## 5. Mail, password-store and account workflows

**Need:** clear native enrollment, synchronization, recovery and readable mail without credential exposure.

**Current boundary:** source-owned mail tooling and isolated pilots exist. Production account authentication, private-key/store recovery and sending authority are separate from synthetic enrollment tests. Do not replace maintained public mail source with a legacy pilot merely because both target the same account provider.

**Smallest next slice:** choose one supported enrollment path and verify its dummy-server native flow before an attended account trial. Make cancellation, retry, lock recovery and sync/send feedback explicit. Review HTML conversion and attachment dispatch as untrusted input.

**Accept:** secrets never enter command arguments, logs, transcripts or public files. Interruptions leave no ambiguous account or lock state; existing OAuth/password profiles are preserved. Offline failure and recovery are visible. A real owner-local sign-in can download and display the expected inbox before separately authorizing sending. Password-store key/subkey expiry and off-device recovery are checked without publishing identity.

**Owner review:** account/provider method, permission to access actual mailbox content, sending, production credential storage and migration. Do not request pasted tokens or passwords.

## 6. Herald: a bounded offline pilot before ingestion

**Need:** a useful plaintext-oriented reading and editorial workflow with traceable sources and reviewable summaries.

**Current boundary:** an offline pilot is not an operational ingestion service. Development-checkout launcher routing, deployment classification, native provider transport, reader acceptance and disclosure/isolation remain separate gaps.

**Smallest next slice:** preserve a generic specimen pipeline with synthetic/public sample inputs, explicit source manifest, provenance and a local reader. Keep owner source preferences and unresolved source identities outside public defaults. Decide the boundary with Newsboat and mail before adding a second feed system.

**Accept:** installed launchers use accepted installed source rather than dirty development checkouts. One specimen is reviewed for fidelity, attribution, uncertainty, duplicate handling and useful reading effort. Source material is treated as data, not instructions. Model transport and external disclosure remain disabled until approved; isolation claims require enforced filesystem/network/identity boundaries rather than an environment variable.

**Owner review:** editorial values, sources, provider disclosure, recurring cost and any unattended ingestion/publication. No historical spending statement renews authority.

## 7. Foreign-document and spreadsheet import

**Need:** safe access to common foreign formats while retaining native plaintext tools.

**Current boundary:** prose import, opener routing and native office choices already ship. A minimal XLSX importer remains a separate feature; selecting openpyxl did not deliver it.

**Smallest next slice:** use the selected openpyxl reader to extract typed cell values from an explicitly chosen worksheet into a format suitable for `sc` or plain text. Recheck dependency availability and verify active defusedxml and intended parser flags. Define what to do with formulas, missing cached results, dates, merged cells and unsupported features before implementing conversion.

**Accept:** synthetic fixtures preserve cell boundaries, coordinates and literal content; reject ambiguous or unsafe serialization instead of producing executable spreadsheet commands. Bound ZIP expansion and parser resource use. Test formula/cache limitations, Unicode, empty cells, large bounds, cancellation and absent dependencies. Do not execute macros, links or external content. Output goes to an explicit new destination, leaving originals unchanged.

**Non-goals:** an Excel-compatible office suite, `.xls`, recalculation, a handwritten OOXML parser, implicit format round trips or restoration of removed OpenBSD LibreOffice routes.

## 8. File managers, pickers and hidden desktop fixtures

**Need:** dependable selection, cancellation, literal-path handoffs and native terminal input.

**Current boundary:** substantial LF/image/opener work already ships. An LF input issue was deferred pending an upstream packaged tcell correction rather than a custom-build workaround. Browser picker and hidden-X observer behavior need explicit closure, not parser-only tests.

**Smallest next slices:** check whether the upstream packaged fix now exists; otherwise retain the wait decision. Qualify picker selection/cancel/output paths against a disposable real application. Repair and review test observer ownership/state parsing before using its result as acceptance.

**Accept:** spaces, Unicode, leading dashes, newlines where supported and cancellation preserve literal file intent. No selection executes shell text. Native GUI fixtures have authenticated private displays, exact owned-process cleanup and bounded observers; invalid process groups or state tokens refuse. Distinguish zombie, live process with unknown start, absence, inspection failure and a reaped direct child; retain the first failure even if cleanup also fails. A PGID alone is not signal authority. Production mouse/TrackPoint acceptance is separately recorded.

**Non-goals:** a speculative permanent watcher or restoring abandoned automount behavior to satisfy stale tests.

## 9. Neovim and application-update qualification

**Need:** an understandable maintained editor without unreviewed bootstrap or plugin execution.

**Smallest next slice:** inventory the actual manager/plugins and their pinned inputs, review download/build/startup hooks, and integrate one explicit update channel into existing user maintenance only if needed.

**Accept:** fixture acquisition failures preserve the previous usable state; no silent bootstrap or dependency-wide latest update occurs. Native fresh startup and a representative edit/save/reopen flow pass after an authorized update. IPE revision, buffer-versus-disk and recovery semantics stay separate from ordinary editor plugin management.

**Owner review:** changing editor behavior, plugin trust, update timing and live restart.

## 10. Coordination, session UI and optional editing features

**Need:** clear task context and deliberate handoffs without maintaining a separate permanently running agent per subject.

**Current boundary:** old candidate campaigns, Messenger/Crew experiments, modal Pi prompt editing and session-plan UI proposals are not universally delivered features. Existing packaged Messenger functionality must be inspected before proposing a second runtime family.

**Smallest next slices:** select a real unresolved user flow, then use native harness capabilities first. For Messenger/Crew, define crash/multiwriter behavior and old-writer retirement before cutover. For session-plan or modal editing, prototype a narrowly scoped opt-in surface with ordinary send/newline/history/external-editor behavior preserved.

**Accept:** owner/session state remains truthful across busy, stopped, interrupted and resumed work. Handoffs preserve exact task/revision and evidence, not inferred authority. UI changes remain bounded at narrow widths and avoid redundant status writes or expensive synchronous verification. No stale dispatch, delayed callback or queued response can masquerade as current completion.

**Non-goals:** mandatory fleet expansion, an alternate task register, speculative summary services or claims of exactly-once external side effects.

## 11. Coding guidance and model experiments

**Need:** practical OpenBSD/Vertrice guidance that improves real work without adding ritual or reading burden.

**Current boundary:** casebooks, control windows and prompt scaffolds do not establish general effectiveness. Some experiments ended with a negative result; retain those results rather than adopting their mechanism by default.

**Smallest next slice:** test one concrete guidance change on comparable held-out tasks, including no-change baseline. Use existing reports/tasks for useful reviewer findings, owner corrections, missed faults, rework and actual time/model cost when available.

**Accept:** outcome evidence distinguishes instruction loading from actual compliance and usefulness. A short guide helps at the real entrypoint without unnecessary delegation, policy wording tests, context duplication or new metrics services.

**Owner review:** values, default loading and any paid model budget. Model availability or a successful control response is not a spending authorization or a quality result.

## 12. Hardware acceptance and firmware preparation

**Need:** qualify the actual target machine and preserve recovery before changing its hardware or firmware.

**Smallest next slice:** a private per-machine acceptance plan linked to generic installed-system checks. Identify the disk, board, chip, current firmware and boot mode; preserve disk contents unless explicitly authorized otherwise. Test display/backlight, keyboard/TrackPoint, network, audio, power/thermal readings, lock, suspend/resume and repeated boot at the required login/restart boundary.

**Accept:** observations distinguish firmware effects, kernel events and X key delivery; working native brightness/audio/radio behavior is not duplicated. Existing APM hooks are not assumed to prove lock acquisition. Network recovery diagnoses the failed layer before proposing a change. PF exposure and backup recovery receive explicit evidence, not mere configuration existence.

**Firmware boundary:** authenticate exact release/tool artifacts, establish correct voltage/wiring/power isolation, prove disconnected programmer communication, make repeated independent matching original reads and retain off-target recovery copies. Preserve board identity privately. Rehearsal on one board does not qualify another. Image-write verification is not successful boot or desktop acceptance.

**Owner review:** exact hardware changes, equipment, disk preservation, payload choice, device access and every privileged/destructive operation. Firmware research is not flash authority. Fn-key implementation remains deferred until hardware/firmware choices settle; do not create a speculative daemon or kernel patch to clear bookkeeping.

## Explicitly not carried as new implementation work

- Already delivered desktop search/tiling, basic office routing, shell-LSP safety, agent finishing fixes and bounded shared-agent/OpenCode source slices. Future changes require a specific residual need.
- Rejected compact-identity targets, abandoned Pi history-suppression patches, obsolete A/p3 runtime families, stale first-adoption prompts and old bootstrap appointments. Preserve useful evidence privately; do not renew them as assignments.
- An automatic USB mounting rewrite. Existing manual mounting/MTP remains the chosen baseline. Phone transfer, palette/focus polish and nonurgent convenience work can be reviewed only after a concrete need and target hardware are identified.
- Blanket task completion, private-record publication, destructive cache/worktree cleanup or claims that public Git contains private runtime backups. Local historical-record disposition and independent recovery verification remain separate owner-controlled closeout work.
