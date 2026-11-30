// general-tools.ts: which assistant messages end on a question, so that with
// the owner away the viceroy answers it.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import path from 'node:path';
import { compileFunction } from 'node:vm';

// Loaded without its imports (Pi's packages are not installed here).
const file = path.join(path.resolve(process.argv[2]), '.config/pi/extensions/general-tools.ts');
const source = stripTypeScriptTypes(readFileSync(file, 'utf8')).replace(/^import[\s\S]*?;\r?\n/gm, '')
  .replaceAll('export function', 'function').replace('export default function', 'function extension');
const endsWithQuestion = compileFunction(source + '\nreturn endsWithQuestion;')();
const say = (...texts) => ({ role: 'assistant', content: texts.map(text => ({ type: 'text', text })) });
assert.equal(endsWithQuestion(say('I found the theme.\n\nIs the dark area the box where you type?')), 'Is the dark area the box where you type?');
assert.equal(endsWithQuestion(say('Done: the clock shows seconds.')), undefined);
assert.equal(endsWithQuestion(say('Why? Because it was slow.\n\nFixed it.')), undefined);
assert.equal(endsWithQuestion({ role: 'user', content: [{ type: 'text', text: 'Why?' }] }), undefined);
assert.equal(endsWithQuestion(say('')), undefined);
console.log('PASS viceroy: a closing question is found, other endings are not');
