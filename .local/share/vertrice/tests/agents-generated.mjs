// The Pi copies of the shared work store and instructions loader match their
// source in .local/share/vertrice-agents. --write makes them match.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(process.argv[2]);
assert(process.argv.length === 3 || process.argv.length === 4 && process.argv[3] === '--write', 'ROOT [--write]');
for (const [from, to] of [
  ['work-store.mjs', 'work-store.mjs'],
  ['adapters/pi/shared-instructions.mjs', 'extensions/shared-instructions.mjs'],
]) {
  const source = path.join(root, '.local/share/vertrice-agents', from);
  const target = path.join(root, '.config/pi', to);
  if (process.argv[3] === '--write') fs.copyFileSync(source, target);
  assert.deepEqual(fs.readFileSync(target), fs.readFileSync(source), `${to} differs from its source: run with --write`);
}
console.log('PASS Pi copies match the shared sources');
