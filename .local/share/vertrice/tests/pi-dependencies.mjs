// dependencies.ts and changes.ts: what the dependency gate allows, asks about
// or refuses, with a stand-in UI; and the lines-changed status text.
import assert from 'node:assert/strict';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const repo = path.resolve(process.argv[2]);
const ext = name => import(pathToFileURL(path.join(repo, '.config/pi/extensions', name)));
const { judge, default: extension } = await ext('dependencies.ts');
const { changes, sizeCheck } = await ext('changes.ts');

const bash = command => judge('bash', { command });
for (const c of ['npm install left-pad', 'npm i -D x', 'cd web && npm ci', 'echo x; npm install', 'npx create-thing',
	'pnpm add x', 'yarn add x', 'bun add x', 'bunx x'])
	assert.equal(bash(c), 'npm', c);
for (const c of ['npm test', 'npm run build', 'npm audit signatures', 'ls node_modules'])
	assert.equal(bash(c), 'allow', c);
for (const c of ['pip install requests', 'python3 -m pip install requests', '.venv/bin/pip install requests',
	'uv pip install requests', 'uv add httpx', 'uv tool install ruff', 'go get example.com/x',
	'go install example.com/x@latest', 'cargo add serde', 'cargo install ripgrep'])
	assert.equal(bash(c), 'add', c);
for (const c of ['doas pkg_add jq', 'uv sync --frozen', 'go mod download', 'go build ./...', 'cargo build --locked'])
	assert.equal(bash(c), 'allow', c);
assert.equal(judge('edit', { path: 'web/package.json' }), 'npm-list');
assert.equal(judge('write', { path: '/r/.local/share/openbsd/pi/packages' }), 'npm-list');
assert.equal(judge('edit', { path: '.local/share/openbsd/npm-approved' }), 'npm-list');
for (const p of ['.local/share/openbsd/pkglist', 'pyproject.toml', 'go.mod', 'Cargo.toml', 'uv.lock', 'src/a.c'])
	assert.equal(judge('edit', { path: p }), 'allow', p);
assert.equal(judge('read', { path: 'package.json' }), 'allow', 'reading is not adding');

// The handler, with a stand-in UI.
let handler;
extension({ on: (name, fn) => { if (name === 'tool_call') handler = fn; } });
const answers = [];
const ctx = (hasUI = true) => ({ hasUI, ui: { confirm: async () => answers.shift() } });
const call = (toolName, input, c = ctx()) => handler({ toolName, input }, c);
assert.equal(await call('bash', { command: 'make' }), undefined);
answers.push(false);
assert.equal((await call('bash', { command: 'npm install x' })).block, true);
answers.push(true);
assert.equal(await call('bash', { command: 'npm install x' }), undefined);
assert.match((await call('bash', { command: 'npm install x' }, ctx(false))).reason, /ask the owner/);
assert.match((await call('edit', { path: 'package.json' }, ctx(false))).reason, /ask the owner/);
assert.equal(await call('bash', { command: 'pip install x' }, ctx(false)), undefined, 'print mode: medium tier allowed');
assert.equal(answers.length, 0);

assert.equal(changes(' 3 files changed, 120 insertions(+), 340 deletions(-)\n'), '+120 −340');
assert.equal(changes(' 1 file changed, 1 insertion(+)\n'), '+1 −0');
assert.equal(changes(' 1 file changed, 2 deletions(-)\n'), '+0 −2');
assert.equal(changes(''), undefined);
// The size check: quiet for a few changed lines, once a change grows or adds files.
assert.equal(sizeCheck(6, 4, 1, []), undefined);
assert.match(sizeCheck(1, 0, 1, ['new.sh']), /\+1 −0 lines in 1 files, 1 new \(new\.sh\)/);
assert.match(sizeCheck(40, 2, 3, []), /^Size check.*\+40 −2 lines in 3 files\./);
console.log('PASS dependencies: npm asks (refused headless), pip/uv/go/cargo adds ask, pkg_add and lock installs allowed; changes status and size check');
