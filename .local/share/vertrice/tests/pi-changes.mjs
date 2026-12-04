// changes.ts: the lines-changed status text and the size check.
import assert from 'node:assert/strict';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const repo = path.resolve(process.argv[2]);
const ext = name => import(pathToFileURL(path.join(repo, '.config/pi/extensions', name)));
const { changes, sizeCheck } = await ext('changes.ts');

assert.equal(changes(' 3 files changed, 120 insertions(+), 340 deletions(-)\n'), '+120 −340');
assert.equal(changes(' 1 file changed, 1 insertion(+)\n'), '+1 −0');
assert.equal(changes(' 1 file changed, 2 deletions(-)\n'), '+0 −2');
assert.equal(changes(''), undefined);
// The size check: quiet for a few changed lines, once a change grows or adds files.
assert.equal(sizeCheck(6, 4, 1, []), undefined);
assert.match(sizeCheck(1, 0, 1, ['new.sh']), /\+1 −0 lines in 1 files, 1 new \(new\.sh\)/);
assert.match(sizeCheck(40, 2, 3, []), /^Size check.*\+40 −2 lines in 3 files\./);
console.log('PASS changes: status text and size check');
