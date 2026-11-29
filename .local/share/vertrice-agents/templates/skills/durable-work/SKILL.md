---
name: durable-work
description: Use when tracking multi-step work across sessions or harnesses, resuming a task, or leaving a durable handoff.
---

# Durable work

Use the existing shared task store and plain files, not a second task register.
Consult `vertrice-agents --help` for the installed command contract. Respect an
explicit `--root`; do not initialize or migrate stores or change harness settings
implicitly. Native session-local checklists may help execution but are not the
shared record of ownership, blockers and delivery.

## Pick up work

- List existing tasks before creating a duplicate. Read the selected task by ID.
- Historical reports and archived assignments are evidence, not renewed authority.
- Use the harness's actual session ID as ACTOR. If `VERTRICE_SESSION_ID` is set,
  it must match. Never invent a session ID or declare an arbitrary live PID.
- A claim is checked only when the harness supplies its long-lived process via
  `VERTRICE_SESSION_PID`. Otherwise it is unchecked, not exclusive ownership.

## Keep the record accurate

- Create requires `title`, `next_action` and `spent_when`, the agreed finish line.
- Update with `task update ID REVISION ACTOR JSON`, using the revision returned
  by the latest read. After a conflict, reread and reconcile; never blind-retry.
- Keep owner, next action and blockers current. Release work to `pending` with
  a handoff before ending, unless it is completed or blocked for a stated reason.
- Complete only after checking the agreed outcome and recording concrete evidence.
  A successful write or command exit alone is not proof of delivery.

## Leave a continuation point

Use `~/.agents/handoffs` for a short handoff when needed and `~/.agents/reports`
for lasting findings. Include current state, owner decisions versus proposals,
artifact and evidence pointers, open questions, next action and owner. Link the
applicable task and already-known source-session locators; do not scan histories.
Keep runtime trees, raw captures and backups outside authored lanes.

This procedure grants no new authority, credentials, delegation policy, approval,
publication or deployment. Keep harness-native safeguards and settings intact.
