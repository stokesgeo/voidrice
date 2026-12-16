# Pi and Crush: what they can do

Pi and Crush are both required supported assistants. Choose the appropriate
interface for the work; neither is a substitute for finishing the other's
installation. `vertrice update` installs both, with Hermes and OpenCode, and
keeps them at their newest releases. A clone alone is
not an installed assistant: start each from the intended working directory,
sign in to the chosen provider inside it, and try a harmless request.

## Pi

| Work | Interface | Boundary |
| --- | --- | --- |
| Files and maintenance | Native file/shell tools, `ask_user`, `admin_step` | Normal user access; administrator approval is not an OS sandbox. |
| Writing | `ipe-pi FILE`, `ipe_editor` | Live unsaved buffer; revision-checked edits and explicit save are separate. Opening a seat does not authorize prose changes. |
| Delegation | Worker, scout, reviewer, tool-free reader | Separate subprocess contexts, not OS compartments; each child with tools checks the agent guard. The reader has no fetch tools. |

See `~/.config/ipe-pi/README.md` for editing and recovery. Pi loads
`~/.agents/AGENTS.md` and the skills in `~/.agents/skills`; the owner's records
are in `~/.local/share/agents` (the records skill).
Pi is stock Pi; Vertrice's extensions, skills and themes are in `~/.config/pi`,
with Pi's own settings, sign-in and sessions. The status line shows a
workflow's whole cost when it used subagents.

## Crush

Run `crush` in the project's directory. It runs in an unveil(2) box: it can
change the project and your home (so it can repair Pi), and read and run the
system; `doas` cannot run. Reading inside the project needs no prompt; Crush
asks before `view` or `ls` go outside it, and the agent guard's hook in the
shipped `~/.config/crush/crushrc` refuses `glob` and `grep` outside it,
the private paths the guard lists, npm installs and npm list edits.
Pi's guards extension asks about the same things. Both catch accidents, not
a command built to evade them.

Sign in to the chosen provider locally in each assistant. No provider account,
credential, personal session or task history is distributed with the defaults.
Keep auth files, tokens, browser cookies and private keys out of conversations.

## The same rules for all four

Pi, Crush, OpenCode and Hermes check one agent guard before a tool runs
(`~/.local/share/openbsd/guard`): the private paths in its `private` and in
your own `~/.agents/private`, files
outside the project, npm installs and npm list edits, and PyPI, Go and
crates installs. Pi and Hermes ask you; Crush refuses what it cannot ask
about and the model asks you; OpenCode refuses private paths and asks about
the rest. With nobody to answer, private paths and npm are refused. It
catches an assistant's mistakes; it is not a sandbox. See the guard's
README for each in detail.

## Separate configuration

Optional LSP servers and remote ingestion, personal-corpus search, device
delivery, remote account controls and cross-device task/Git return services
are not configured by these defaults. A listed tool or skill does not supply a
backend or authorize account access. Browser MCP package availability alone
does not establish a configured service or a private browser-worker sandbox.

Web search is the exception: every assistant searches and reads the web
through Exa with no key or account (Pi and Crush through Exa's MCP, OpenCode
and Hermes through their own web tools), and yt-dlp reads video captions.
Any other external service needs its own reviewed configuration and
authority. Do not silently install a filesystem bridge or
reuse signed-in browser state. General assistant access is unconfined; role
names and prompts do not isolate credentials. Scan results do not establish
source interpretation, and captions alone are not visual evidence.
