// The shared-instructions extension, as Pi loads it; no SDK/model.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';

const repo = path.resolve(process.argv[2]);
const agent = path.join(repo, '.config/pi');
const { snapshotOwner, default: extension } = await import(pathToFileURL(path.join(agent, 'extensions/shared-instructions.js')));
const tmp = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'pi-shared-instructions-')));
const put = (file, bytes, mode = 0o600) => { fs.mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 }); fs.writeFileSync(file, bytes, { mode }); };
let checks = 0;
const check = fn => { fn(); checks++; };
const savedHome = process.env.HOME;
try {
  const home = path.join(tmp, 'owner'), file = path.join(home, '.agents/AGENTS.md');
  fs.mkdirSync(home, { mode: 0o700 });
  check(() => assert.equal(snapshotOwner(home).status, 'missing'));
  const text = 'OWNER-CANONICAL-SENTINEL\n';
  put(file, text);
  const snapshot = snapshotOwner(home);
  check(() => assert.equal(snapshot.status, 'loaded'));
  check(() => assert.equal(snapshot.sha256, createHash('sha256').update(text).digest('hex')));
  check(() => assert.equal(snapshot.text, text));
  process.env.HOME = home;
  const handlers = {}, commands = {}, messages = [];
  extension({ on: (name, handler) => { handlers[name] = handler; }, registerCommand: (name, command) => { commands[name] = command; } });
  const ctx = { hasUI: true, ui: { setStatus: (...args) => messages.push(args), notify: (...args) => messages.push(args) } };
  handlers.session_start({}, ctx);
  fs.writeFileSync(file, 'LATER-EDIT-NOT-AUTOMATICALLY-ADOPTED\n');
  const base = 'GLOBAL-AGENTS\nPROJECT-AGENTS\nBASELINE-SEALED-APPEND\nOWNER-NATIVE-APPEND\n';
  for (let i = 0; i < 2; i++) {
    const rendered = handlers.before_agent_start({ systemPrompt: base }, ctx).systemPrompt;
    check(() => assert(rendered.startsWith(base)));
    check(() => assert.equal(rendered.split('OWNER-CANONICAL-SENTINEL').length - 1, 1));
    check(() => assert(!rendered.includes('LATER-EDIT')));
    check(() => assert(!rendered.includes(snapshot.sha256))); // the SHA is shown on request, not in the prompt
  }
  // Without context files (pi --no-context-files), the shared ones stay out too.
  check(() => assert.equal(handlers.before_agent_start({ systemPrompt: base, systemPromptOptions: { contextFiles: [] } }, ctx), undefined));
  check(() => assert(handlers.before_agent_start({ systemPrompt: base, systemPromptOptions: { contextFiles: [{ path: 'x' }] } }, ctx)
    .systemPrompt.includes('OWNER-CANONICAL-SENTINEL')));
  check(() => assert.deepEqual(messages, [['vertrice-shared-home', 'shared home: loaded']]));
  await commands['shared-home'].handler('', ctx);
  check(() => assert(String(messages.at(-1)).includes(snapshot.sha256)));
  fs.writeFileSync(file, '');
  check(() => assert.equal(snapshotOwner(home).status, 'refused'));
  fs.writeFileSync(file, text);
  fs.renameSync(file, file + '.saved');
  fs.symlinkSync(file + '.saved', file);
  check(() => assert.equal(snapshotOwner(home).status, 'refused'));
  fs.unlinkSync(file);
  fs.renameSync(file + '.saved', file);
  fs.writeFileSync(file, Buffer.alloc(128 * 1024 + 1, 120));
  check(() => assert.equal(snapshotOwner(home).status, 'refused'));
  fs.writeFileSync(file, Buffer.from([0xff]));
  check(() => assert.equal(snapshotOwner(home).status, 'refused'));
  fs.writeFileSync(file, text);
  fs.unlinkSync(file);
  const absentHandlers = {}, absentMessages = [];
  extension({ on: (name, handler) => { absentHandlers[name] = handler; } });
  const absentCtx = { hasUI: true, ui: { setStatus: (...args) => absentMessages.push(args), notify: (...args) => absentMessages.push(args) } };
  check(() => assert.equal(absentHandlers.before_agent_start({ systemPrompt: base }, absentCtx), undefined));
  check(() => assert(absentMessages.some(row => String(row).includes('shared home: missing'))));
  check(() => assert(!fs.existsSync(file)));
  console.log(`PASS ${checks} owner snapshot safety/provenance and prompt hook assertions; SDK loading untested`);
} finally {
  if (savedHome === undefined) delete process.env.HOME; else process.env.HOME = savedHome;
  fs.rmSync(tmp, { recursive: true, force: true });
}
