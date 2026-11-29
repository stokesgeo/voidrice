// privacy.ts: which tool calls it allows, asks about or refuses, with a
// stand-in UI and a scratch home holding ~/.agents/private.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const repo = path.resolve(process.argv[2]);
const home = fs.mkdtempSync(path.join(os.tmpdir(), 'pi-privacy-'));
process.env.HOME = home;
fs.mkdirSync(path.join(home, '.agents'));
fs.copyFileSync(path.join(repo, '.agents/private'), path.join(home, '.agents/private'));
fs.mkdirSync(path.join(home, 'proj'));
fs.mkdirSync(path.join(home, 'other'));
const { judge, privateList, default: extension } = await import(pathToFileURL(path.join(repo, '.config/pi/extensions/privacy.ts')));

const list = privateList(home, fs.readFileSync(path.join(home, '.agents/private'), 'utf8'));
const cwd = path.join(home, 'proj');
const kind = (tool, input) => judge(cwd, home, list, tool, input).kind;
assert.equal(kind('read', { path: 'src/a.c' }), 'allow');
assert.equal(kind('ls', {}), 'allow');
assert.equal(kind('read', { path: '../other/notes' }), 'ask');
assert.equal(kind('edit', { path: '~/.config/crush/crushrc' }), 'ask', 'another harness: ask');
assert.equal(kind('read', { path: '~/.ssh/id_ed25519' }), 'private');
assert.equal(kind('grep', { pattern: 'x', path: `${home}/.local/share/mail/inbox` }), 'private');
assert.equal(kind('read', { path: '~/.config/pi/auth.json' }), 'private');
assert.equal(kind('bash', { command: 'cat ~/.ssh/config' }), 'private');
assert.equal(kind('bash', { command: 'ls $HOME/.password-store' }), 'private');
assert.equal(kind('bash', { command: 'make test' }), 'allow');

// The handler: answers come from a stand-in UI.
let handler;
extension({ on: (name, fn) => { if (name === 'tool_call') handler = fn; } });
const answers = [];
const ctx = (hasUI = true) => ({ hasUI, sessionManager: { getCwd: () => cwd },
	ui: { select: async () => answers.shift(), confirm: async () => answers.shift() } });
const call = (toolName, input, c = ctx()) => handler({ toolName, input }, c);
assert.equal(await call('read', { path: 'a.c' }), undefined);
answers.push('No');
assert.equal((await call('read', { path: '../other/x' })).block, true);
answers.push(`Allow ${home}/other for this session`);
assert.equal(await call('read', { path: '../other/x' }), undefined);
assert.equal(await call('read', { path: '../other/y' }), undefined, 'remembered for the session');
answers.push(false);
assert.equal((await call('read', { path: '~/.ssh/id' })).block, true);
answers.push(true);
assert.equal(await call('read', { path: '~/.ssh/id' }), undefined);
assert.equal(await call('read', { path: '../elsewhere' }, ctx(false)), undefined, 'print mode: outside allowed');
assert.match((await call('read', { path: '~/.ssh/id' }, ctx(false))).reason, /private/);
fs.rmSync(home, { recursive: true, force: true });
console.log('PASS privacy: inside allowed, outside asks (remembered per directory), private always asks');
