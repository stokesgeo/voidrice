import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { compileFunction } from 'node:vm';
const root = path.resolve(process.argv[2]);
const here = path.join(root, '.local/share/openbsd/pi/portable');
const bytes = fs.readFileSync(here + '/runtime-patches.json');
const hash = value => createHash('sha256').update(value).digest('hex');
assert.equal(hash(bytes), JSON.parse(fs.readFileSync(here + '/dependencies.json')).runtimePatchesSha256);
const specs = JSON.parse(bytes).filter(item => item.prepend?.includes('inheritedTerminalModesReset'));
assert.equal(specs.length, 2);
const reset = '\x1b[?1000l\x1b[?1002l\x1b[?1003l\x1b[?1004l\x1b[?1006l\x1b[?1049l';
for (const item of specs) {
  const pair = item.replacements.find(([before]) => before.includes('start()'));
  assert(pair);
  const after = pair[1];
  const marker = after.includes('this.stopped = false') ? 'this.stopped = false' : 'this.stopped=!1';
  const body = after.slice(after.indexOf('{') + 1, after.indexOf(marker));
  const prefix = compileFunction(item.prepend + '\nreturn function(){' + body + '};', ['process']);
  for (const tty of [[true, true], [false, true], [true, false], [false, false]]) {
    const fake = { stdin: { isTTY: tty[0] }, stdout: { isTTY: tty[1] } };
    const start = prefix(fake), writes = [];
    const dialog = { terminal: { write: text => writes.push(text) } };
    start.call(dialog);
    start.call({ terminal: dialog.terminal });
    assert.deepEqual(writes, tty.every(Boolean) ? [reset] : []);
    fake.stdin.isTTY = fake.stdout.isTTY = true;
    start.call(dialog);
    assert.deepEqual(writes, [reset]);
  }
  const writes = [], start = prefix({ stdin: { isTTY: true }, stdout: { isTTY: true } });
  const terminal = { write: text => writes.push(text) };
  start.call({ terminal });
  terminal.write('fullscreen-enter');
  start.call({ terminal });
  assert.deepEqual(writes, [reset, 'fullscreen-enter']);
}
const launcher = fs.readFileSync(path.join(root, '.local/bin/openbsd/pi'), 'utf8');
assert(!launcher.includes('1000l') && !launcher.includes('1049l'));
assert(launcher.includes('exec "$entry" "$@"'));
console.log('PASS modular/bundled reset recipe, TTY guards and shared-instance one-shot; source fragments and modeled fullscreen ordering, not native CLI acceptance');
