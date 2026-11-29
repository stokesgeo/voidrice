// workflow-cost.ts: the session's own model costs plus its subagents'.
import assert from 'node:assert/strict';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const repo = path.resolve(process.argv[2]);
const { workflowCost, default: extension } = await import(pathToFileURL(path.join(repo, '.pi/agent/extensions/workflow-cost.ts')));
const assistant = cost => ({ type: 'message', message: { role: 'assistant', usage: { cost: { total: cost } } } });
const subagent = (...costs) => ({ type: 'message', message: { role: 'toolResult', toolName: 'subagent',
	details: { results: costs.map(cost => ({ usage: { cost } })) } } });
const entries = [assistant(0.25), subagent(0.5, 0.125), { type: 'custom' }, assistant(0.125),
	{ type: 'message', message: { role: 'toolResult', toolName: 'bash', details: { results: [{ usage: { cost: 9 } }] } } }];
assert.deepEqual(workflowCost(entries), { own: 0.375, subagents: 0.625 });

const handlers = {}, statuses = [];
extension({ on: (name, handler) => { handlers[name] = handler; } });
const ctx = entries => ({ sessionManager: { getBranch: () => entries }, ui: { setStatus: (...a) => statuses.push(a) } });
handlers.turn_end({}, ctx(entries));
assert.deepEqual(statuses.at(-1), ['workflow-cost', 'workflow $1.000 (subagents $0.625)']);
handlers.session_start({}, ctx([assistant(1)]));
assert.deepEqual(statuses.at(-1), ['workflow-cost', undefined], 'no subagents: Pi\'s own cost is the total');
console.log('PASS workflow cost adds subagent results to the session\'s own');
