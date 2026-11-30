// dependencies.ts and changes.ts: what the dependency gate allows, asks about
// or refuses, with a stand-in UI; and the lines-changed status text.
import assert from 'node:assert/strict';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const repo = path.resolve(process.argv[2]);
const ext = name => import(pathToFileURL(path.join(repo, '.config/pi/extensions', name)));
const { judge, default: extension } = await ext('dependencies.ts');
const { changes } = await ext('changes.ts');

const bash = (command, env = {}) => judge('bash', { command }, env);
for (const c of ['npm install left-pad', 'npm i -D x', 'cd web && npm ci', 'echo x; npm install', 'npx create-thing',
	'pnpm add x', 'yarn add x', 'bun add x', 'bunx x'])
	assert.equal(bash(c), 'npm', c);
for (const c of ['npm test', 'npm run build', 'npm audit signatures', 'ls node_modules'])
	assert.equal(bash(c), 'allow', c);
assert.equal(bash('pip install requests'), 'pip');
assert.equal(bash('python3 -m pip install requests'), 'pip');
assert.equal(bash('pip install requests', { VIRTUAL_ENV: '/x/.venv' }), 'allow', 'inside a venv');
assert.equal(bash('.venv/bin/pip install requests'), 'allow');
assert.equal(bash('uv pip install requests'), 'allow');
for (const c of ['doas pkg_add jq', 'uv add httpx', 'uv sync --frozen', 'go get example.com/x', 'cargo add serde'])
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
assert.equal(await call('bash', { command: 'pip install x' }, ctx(false)), undefined, 'print mode: pip allowed');
assert.equal(answers.length, 0);

assert.equal(changes(' 3 files changed, 120 insertions(+), 340 deletions(-)\n'), '+120 −340');
assert.equal(changes(' 1 file changed, 1 insertion(+)\n'), '+1 −0');
assert.equal(changes(' 1 file changed, 2 deletions(-)\n'), '+0 −2');
assert.equal(changes(''), undefined);
console.log('PASS dependencies: npm asks (refused headless), pip asks outside a venv, the rest allowed; changes status');
