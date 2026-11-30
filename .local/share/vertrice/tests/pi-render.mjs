import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as os from 'node:os';
import * as path from 'node:path';
import { stripTypeScriptTypes } from 'node:module';
import { compileFunction } from 'node:vm';
const root = process.argv[2];
const extensionDir = path.join(root, '.config/pi/extensions/subagent');
const strip = file => stripTypeScriptTypes(readFileSync(file, 'utf8'))
  .replace(/^import[\s\S]*?;\r?\n/gm, '').replaceAll('export function', 'function');
const truncateToWidth = (text, width) => [...text].slice(0, Math.max(0, width)).join('');
const wrapTextWithAnsi = (text, width) => text.split('\n').flatMap(line => {
  const chars = [...line], lines = [];
  do { lines.push(chars.splice(0, Math.max(1, width)).join('')); } while (chars.length);
  return lines;
});
class Text {
  constructor(text) { this.text = text; }
  render(width) { return wrapTextWithAnsi(this.text, width); }
}
const helpers = compileFunction(strip(path.join(extensionDir, 'compact-ui.ts')) +
  '\nreturn {callView,resultView,inspectorLines,safeText,usageLine};',
  ['Text', 'truncateToWidth', 'visibleWidth', 'wrapTextWithAnsi'])(Text, truncateToWidth, text => [...text].length, wrapTextWithAnsi);
let source = strip(path.join(extensionDir, 'index.ts')).replace('export default function', 'function extension');
source = source.slice(0, source.indexOf('async function runSingleAgent')) + source.slice(source.indexOf('const TaskItem'));
const launched = [];
const runSingleAgent = (...args) => new Promise(resolve => launched.push({ args, resolve }));
const fixtureProcess = { env: {} };
const globals = { ...helpers, os, path, Type: new Proxy({}, { get: () => () => ({}) }),
  StringEnum: () => ({}), __dirname: extensionDir, process: fixtureProcess,
  wrapTextWithAnsi, discoverAgents: () => [], runSingleAgent };
const { extension, workerState } = compileFunction(source + '\nreturn {extension,workerState};', Object.keys(globals))(...Object.values(globals));
let tool;
const events = {}, commands = {}, shortcuts = {}, widgets = new Map();
extension({ registerTool: value => { tool = value; }, on: (name, fn) => { events[name] = fn; },
  registerCommand: (name, value) => { commands[name] = value; },
  registerShortcut: (name, value) => { shortcuts[name] = value; } });
const theme = { fg: (_color, text) => text, bold: text => text };
const row = (exitCode, extra = {}) => ({ agent: 'worker', agentSource: 'user',
  task: 'Exact assignment. Further details\nsecond line', exitCode,
  messages: [{ role: 'assistant', content: [{ type: 'thinking', thinking: 'PRIVATE-THINKING' },
    { type: 'toolCall', name: 'read', arguments: { path: '/fixture/path' } }, { type: 'text', text: 'FINAL-OUTPUT' }],
    usage: { input: 10, output: 2, cacheRead: 3, cacheWrite: 4, cost: { total: 0.125 } } },
    { role: 'toolResult', content: [{ type: 'text', text: 'RAW-RESULT' }] }], stderr: '',
  usage: { input: 999, output: 999, cost: 999, contextTokens: 999 }, ...extra });
let checks = 0;
const check = fn => { fn(); checks++; };
const render = (component, width = 120) => {
  const lines = component.render(width);
  check(() => assert(lines.every(line => [...line].length <= width)));
  return lines.join('\n');
};
for (const mode of ['single', 'chain', 'parallel']) {
  for (const code of [-2, -1, 0, 1, 130]) {
    for (const expanded of [false, true]) {
      const r = row(code, { step: 1, stderr: code > 0 ? 'diagnostic failure' : '' });
      const args = mode === 'single' ? r : { [mode === 'chain' ? 'chain' : 'tasks']: [r] };
      const context = { state: {}, isPartial: code < 0, executionStarted: true };
      const call = tool.renderCall(args, theme, context);
      const result = tool.renderResult({ content: [], details: { mode, results: [r] } },
        { expanded, isPartial: code < 0 }, theme, context);
      check(() => assert.equal(render(call), ''));
      const view = render(result);
      check(() => assert(view.includes('worker')));
      check(() => assert(!view.includes('PRIVATE-THINKING')));
      for (const raw of ['RAW-RESULT', '/fixture/path']) check(() => assert(!view.includes(raw)));
      if (expanded) {
        check(() => assert(view.includes(r.task)));
        check(() => assert(view.includes('FINAL-OUTPUT')));
        check(() => assert(view.includes('Reported: 19 tokens')));
        check(() => assert(!view.includes('999')));
        if (code > 0) check(() => assert(view.includes('diagnostic failure')));
      } else {
        for (const detail of ['FINAL-OUTPUT', 'Reported:']) check(() => assert(!view.includes(detail)));
        check(() => assert(view.includes('Exact assignment.')));
      }
      for (const width of [8, 20, 40]) render(result, width);
    }
  }
}
for (const [r, state] of [[row(-2), 'queued'], [row(-1), 'running'], [row(0), 'done'],
  [row(1), 'failed'], [row(130), 'cancelled'], [row(0, { messages: [] }), 'incomplete'],
  [row(0, { captureIncomplete: true }), 'incomplete'], [row(0, { stderr: 'warning' }), 'done']]) {
  check(() => assert.equal(workerState(r), state));
}
check(() => assert.equal(helpers.safeText('\x1b]52;c;secret\x07safe\x1b[31m'), 'safe'));
check(() => assert(shortcuts['alt+w'] && commands.workers));
let inspector;
const ctx = { hasUI: true, mode: 'tui', cwd: '/fixture', model: { provider: 'fixture', id: 'fixture' },
  sessionManager: { getSessionId: () => 'fixture', getLeafId: () => 'anchor', getBranch: () => [] },
  ui: { setWidget: (key, value) => widgets.set(key, value), notify() {},
    custom: async factory => { inspector = factory({ requestRender() {}, terminal: { rows: 100 } }, theme, { matches: () => false }, () => {}); } } };
const refused = await tool.execute('refusal', { agent: 'worker', task: 'fixture', agentScope: 'project' }, undefined, undefined, ctx);
check(() => assert(refused.isError));
check(() => assert.equal(launched.length, 0));
check(() => assert.equal(widgets.get('subagent-workers'), undefined));
const active = tool.execute('active', { agent: 'worker', task: 'Live assignment' }, undefined, undefined, ctx);
check(() => assert.equal(widgets.get('subagent-workers'), undefined));
const launch = launched.shift();
launch.args[8]({ content: [], details: launch.args[9]([row(-1, { processActive: true })]) });
check(() => assert.equal(render(widgets.get('subagent-workers')()), '1 running workers'));
await commands.workers.handler('inspect', ctx);
const detail = render(inspector);
check(() => assert(detail.includes('FINAL-OUTPUT') && !detail.includes('RAW-RESULT')));
// Full names over compactness (owner): a long worker name and task are never
// cut short or given an ellipsis; they wrap at the terminal edge.
const longName = 'documentation-consistency-reviewer', longTask = 'Check every man page section against the installed commands and report mismatches';
for (const width of [80, 40, 24]) {
  const lines = helpers.resultView([row(0, { agent: longName, task: longTask })], 'single', workerState, false, theme, { state: {} }).render(width);
  const text = lines.join('');   // the stand-in wraps by characters; Pi's own wraps at words
  check(() => assert(text.includes(longName) && text.includes(longTask) && !text.includes('…'), `width ${width}: ${text}`));
  check(() => assert(lines.every(l => l.length <= width), `width ${width}: a line is wider than the terminal`));
}
const raw = helpers.inspectorLines([row(0)], workerState, true, 120).join('\n');
check(() => assert(raw.includes('RAW-RESULT') && raw.includes('/fixture/path')));
launch.resolve(row(0));
await active;
check(() => assert.equal(widgets.get('subagent-workers'), undefined));
for (const [id, params] of [
  ['empty-chain-parallel', { chain: [], tasks: [{ agent: 'worker', task: 'Parallel fallback' }] }],
  ['empty-chain-single', { chain: [], agent: 'worker', task: 'Chain fallback' }],
  ['empty-tasks-single', { tasks: [], agent: 'worker', task: 'Tasks fallback' }],
]) {
  const pending = tool.execute(id, params, undefined, undefined, ctx);
  const dispatched = launched.shift();
  check(() => assert.equal(dispatched.args[4], params.task ?? params.tasks[0].task));
  check(() => assert.equal(dispatched.args[6], undefined));
  dispatched.resolve(row(0));
  await pending;
}
for (const aborted of [false, true]) {
  const controller = new AbortController();
  const pending = tool.execute(`chain-${aborted}`, { chain: [
    { agent: 'worker', task: 'First step' }, { agent: 'later', task: 'Never launched' },
  ] }, controller.signal, undefined, ctx);
  const dispatched = launched.shift();
  if (aborted) controller.abort();
  const first = row(aborted ? 130 : 1, { step: 1 });
  dispatched.resolve(first);
  const result = await pending;
  check(() => assert.deepEqual(result.details.results, [first]));
  check(() => assert.equal(launched.length, 0));
  const later = result.details.overviewResults[1];
  check(() => assert.equal(later.resultIndex, undefined));
  check(() => assert.equal(later.overviewState, aborted ? 'cancelled' : 'skipped'));
}
const shutting = tool.execute('shutdown', { agent: 'worker', task: 'Shutdown fixture' }, undefined, undefined, ctx);
const last = launched.shift();
last.args[8]({ content: [], details: last.args[9]([row(-1, { processActive: true })]) });
check(() => assert(widgets.get('subagent-workers')));
events.session_shutdown({}, ctx);
check(() => assert.equal(widgets.get('subagent-workers'), undefined));
last.resolve(row(0));
await shutting;
check(() => assert.equal(widgets.get('subagent-workers'), undefined));
console.log(`PASS ${checks} registered renderer, inspector, dispatch and lifecycle assertions; synthetic layout primitives, not native terminal acceptance`);
