// footer.ts: the lines it draws, and the workflow cost (the session's own
// model costs plus its subagents').
import assert from 'node:assert/strict';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { registerHooks } from 'node:module';

const repo = path.resolve(process.argv[2]);
// Pi supplies pi-tui to extensions; here a plain line wrapper stands in.
const tui = 'data:text/javascript,' + encodeURIComponent(
	'export const wrapTextWithAnsi = (text, width) => text.length <= width ? [text] : [text.slice(0, width), text.slice(width)];');
registerHooks({ resolve: (spec, ctx, next) =>
	spec === '@earendil-works/pi-tui' ? { url: tui, shortCircuit: true } : next(spec, ctx) });
const { workflowCost, footerLines } = await import(pathToFileURL(path.join(repo, '.config/pi/extensions/footer.ts')));
const assistant = cost => ({ type: 'message', message: { role: 'assistant', usage: { cost: { total: cost } } } });
const subagent = (...costs) => ({ type: 'message', message: { role: 'toolResult', toolName: 'subagent',
	details: { results: costs.map(cost => ({ usage: { cost } })) } } });
const entries = [assistant(0.25), subagent(0.5, 0.125), { type: 'custom' }, assistant(0.125),
	{ type: 'message', message: { role: 'toolResult', toolName: 'bash', details: { results: [{ usage: { cost: 9 } }] } } }];
assert.deepEqual(workflowCost(entries), { own: 0.375, subagents: 0.625 });

const theme = { fg: (role, text) => `<${role}>${text}</${role}>` };
const data = { getGitBranch: () => 'main', getExtensionStatuses: () => new Map([['b', 'two'], ['a', 'one']]) };
const ctx = (usage, branch) => ({ model: { provider: 'p', id: 'm', reasoning: true }, thinkingLevel: 'high',
	getContextUsage: () => usage,
	sessionManager: { getBranch: () => branch, getCwd: () => process.env.HOME + '/src/x', getSessionName: () => 'fix bug' } });
const lines = footerLines(ctx({ tokens: 150000, contextWindow: 200000, percent: 75 }, entries), theme, data, 200);
assert.deepEqual(lines, [
	'p/m · thinking high · <warning>context 150k/200k</warning> · $1.00 (subagents $0.63)',
	'<dim>~/src/x (main) · fix bug</dim>',
	'one · two',
]);
assert.match(footerLines(ctx({ tokens: 195000, contextWindow: 200000, percent: 97.5 }, []), theme, data, 200)[0], /<error>context 195k\/200k<\/error>$/);
console.log('PASS footer: model, context, workflow cost with subagents, place, statuses');
