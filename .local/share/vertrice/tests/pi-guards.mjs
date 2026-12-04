// guards.ts: what Pi allows, asks about or refuses, through the agent guard,
// with a stand-in UI and a scratch home holding ~/.agents/private and the
// guard.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const repo = path.resolve(process.argv[2]);
const home = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'pi-guards-')));
process.env.HOME = home;
process.env.PYTHONDONTWRITEBYTECODE = '1';
fs.mkdirSync(path.join(home, '.agents'));
fs.copyFileSync(path.join(repo, '.agents/private'), path.join(home, '.agents/private'));
fs.mkdirSync(path.join(home, '.local/share/openbsd'), { recursive: true });
fs.symlinkSync(path.join(repo, '.local/share/openbsd/guard'), path.join(home, '.local/share/openbsd/guard'));
fs.mkdirSync(path.join(home, 'proj'));
fs.mkdirSync(path.join(home, 'other'));
const cwd = path.join(home, 'proj');
const { default: extension } = await import(pathToFileURL(path.join(repo, '.config/pi/extensions/guards.ts')));

let handler;
extension({ on: (name, fn) => { if (name === 'tool_call') handler = fn; } });
const answers = [];
const ctx = (hasUI = true) => ({ hasUI, sessionManager: { getCwd: () => cwd },
	ui: { select: async () => answers.shift(), confirm: async () => answers.shift() } });
const call = (toolName, input, c = ctx()) => handler({ toolName, input }, c);
const refused = async (toolName, input, c, why) => {
	const r = await call(toolName, input, c);
	assert.equal(r?.block, true, `${toolName} ${JSON.stringify(input)} not refused`);
	if (why) assert.match(r.reason, why);
};

// Inside the project, and ordinary commands: no question.
assert.equal(await call('read', { path: 'a.c' }), undefined);
assert.equal(await call('bash', { command: 'make test' }), undefined);
assert.equal(await call('bash', { command: 'doas pkg_add foo' }), undefined, 'OpenBSD packages are allowed');
// Outside: asked, remembered per directory for the session; allowed in print mode.
answers.push('No');
await refused('read', { path: '../other/x' });
answers.push(`Allow ${home}/other for this session`);
assert.equal(await call('read', { path: '../other/x' }), undefined);
assert.equal(await call('read', { path: '../other/y' }), undefined, 'remembered for the session');
assert.equal(await call('read', { path: '../elsewhere' }, ctx(false)), undefined, 'print mode: outside allowed');
// Private: asked every time; refused in print mode.
answers.push(false);
await refused('read', { path: '~/.ssh/id_ed25519' });
answers.push(true);
assert.equal(await call('read', { path: '~/.ssh/id_ed25519' }), undefined);
await refused('read', { path: '~/.ssh/id_ed25519' }, ctx(false), /private/);
await refused('bash', { command: 'cat ~/.ssh/id_ed25519' }, ctx(false), /private/);
// Dependencies: npm asked, refused in print mode; PyPI and the like asked, allowed in print mode.
answers.push(false);
await refused('bash', { command: 'npm install x' });
answers.push(true);
assert.equal(await call('bash', { command: 'npm install x' }), undefined);
await refused('bash', { command: 'npm install x' }, ctx(false), /ask the owner/);
await refused('edit', { path: 'package.json' }, ctx(false), /ask the owner/);
assert.equal(await call('bash', { command: 'pip install x' }, ctx(false)), undefined, 'print mode: medium tier allowed');
answers.push(false);
await refused('bash', { command: 'pip install x' });
assert.equal(answers.length, 0);
// No guard: every call refused, with the reason.
fs.unlinkSync(path.join(home, '.local/share/openbsd/guard'));
await refused('read', { path: 'a.c' }, ctx(), /guard could not run/);
fs.rmSync(home, { recursive: true, force: true });
console.log('PASS guards: inside allowed, outside asks (per directory), private and npm always ask, print mode refuses them');
