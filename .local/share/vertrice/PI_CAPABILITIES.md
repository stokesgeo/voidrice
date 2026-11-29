# Pi and Crush — capabilities and boundaries

Pi and Crush are both required supported assistants. Choose the appropriate
interface for the work; neither is a substitute for finishing the other's
installation. Run `vertrice-pi-setup` and `vertrice-crush-setup` as the ordinary
user; `vertrice-update` keeps both at their newest releases.

## Pi

| Work | Interface | Boundary |
| --- | --- | --- |
| Files and maintenance | Native file/shell tools, `ask_user`, `admin_step` | Normal user access; administrator approval is not an OS sandbox. |
| Writing | `ipe-pi FILE`, `ipe_editor` | Live unsaved buffer; revision-checked edits and explicit save are separate. Opening a seat does not authorize prose changes. |
| Durable work | `work_task`, task widget | Local Markdown records with revision and lock checks; not cross-device synchronization or proof of completion. |
| Working context | `context_search`, `context_read` | Explicit local manifest with path/line/hash evidence; not full-corpus or web search. |
| Delegation | Worker, scout, reviewer, tool-free reader | Separate subprocess contexts, not OS compartments. The reader has no fetch tools. |

See `~/.config/ipe-pi/README.md` for editing and recovery. Tasks default to the
shared home `~/.agents` (see `.local/share/vertrice-agents/README.md`);
`VERTRICE_WORK_DIR` selects another store.
Pi is stock Pi; Vertrice's extensions, skills and themes are in `~/.config/pi`,
with Pi's own settings, sign-in and sessions. The status line shows a
workflow's whole cost when it used subagents.

## Crush

Run `crush` in the project's directory. It runs in an unveil(2) box: it can
change the project and your home (so it can repair Pi), and read and run the
system; `doas` cannot run. Reading inside the project needs no prompt; Crush
asks before `view` or `ls` go outside it, and the privacy hook in the shipped
`~/.config/crush/crushrc` refuses `glob` and `grep` outside it and anything
listed in `~/.agents/private`. Pi's privacy extension asks for the same
things. Both catch accidents, not a command built to evade them.

Sign in to the chosen provider locally in each assistant. No provider account,
credential, personal session or task history is distributed with the defaults.
Keep auth files, tokens, browser cookies and private keys out of conversations.

## Separate configuration

Optional LSP servers and remote ingestion, personal-corpus search, device
delivery, remote account controls and cross-device task/Git return services
are not configured by these defaults. A listed tool or skill does not supply a
backend or authorize account access. Browser MCP package availability alone
does not establish a configured service or a private browser-worker sandbox.

Pi has native MCP support, but an external service needs its own reviewed
configuration and authority. Do not silently install a filesystem bridge or
reuse signed-in browser state. General assistant access is unconfined; role
names and prompts do not isolate credentials. Scan results do not establish
source interpretation, and captions alone are not visual evidence.
