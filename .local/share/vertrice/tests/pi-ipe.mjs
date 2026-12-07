// Isolated real Neovim IPC, synthetic prose only; no production editor/config/state.
import assert from 'node:assert/strict';
import * as fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { spawn, execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { pathToFileURL } from 'node:url';
import http from 'node:http';
const exec = promisify(execFile);
process.umask(0o077); // Same private creation policy as the ipe-pi launcher.
const source = path.resolve(process.argv[2] || '.');
const { editorRequest } = await import(pathToFileURL(path.join(source, '.config/pi/ipe-client.mjs')));
const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'pi-ipe-'));
const file = path.join(dir, 'page with quote\' space.md');
const socket = path.join(dir, 'editor.sock');
await fs.writeFile(file, 'alpha  \nbeta\ngamma\n');
const env = { ...process.env, PATH: path.join(source, '.local/bin') + ':' + process.env.PATH, NVIM_APPNAME: 'ipe-pi', XDG_CONFIG_HOME: path.join(source, '.config'),
  XDG_DATA_HOME: path.join(dir, 'data'), XDG_STATE_HOME: path.join(dir, 'state'), XDG_CACHE_HOME: path.join(dir, 'cache'),
  IPE_BACKUP_DIR: path.join(dir, 'backups'), IPE_PI_ROOT: dir, IPE_PI_AUTOSTART: '0' };
const child = spawn('nvim', ['--headless', '--listen', socket, file], { env, cwd: dir, stdio: ['pipe', 'pipe', 'pipe'] });
let stderr = ''; child.stderr.on('data', x => { stderr += x; });
const remote = async code => {
  const expression = code.includes(';') ? `(function() ${code}; return true end)()` : code;
  return (await exec('nvim', ['--server', socket, '--remote-expr', `luaeval(${JSON.stringify(expression)})`], { env })).stdout.trim();
};
let checks = 0;
const check = (a, b) => { assert.deepEqual(a, b); checks++; };
const rejects = async (fn, pattern) => { await assert.rejects(fn, pattern); checks++; };
try {
  const durability = await exec('nvim', ['--headless', '-u', 'NONE', '-i', 'NONE', '-n', '-l',
    path.join(source, '.local/share/vertrice/tests/pi-ipe-durability.lua'), source, dir], { env });
  console.log(durability.stdout + durability.stderr);
  for (let i = 0; ; i++) {
    try { env.IPE_PI_ID = await remote("require('ipe.pi').id"); break; }
    catch (e) { if (i > 100 || child.exitCode !== null) throw new Error(`startup: ${stderr} ${e}`); await new Promise(r => setTimeout(r, 30)); }
  }
  env.NVIM = socket;
  const call = q => editorRequest(q, undefined, env);
  // A schema-valid megabyte request must be refused before RPC, not fail E2BIG
  // with an unknown outcome. Linux's per-argument cap is below ARG_MAX too.
  const untouched = await call({ action: 'read' });
  await rejects(() => call({ action: 'apply', path: file, revision: untouched.revision,
    operations: [{ start: 1, before: 'x'.repeat(500000), after: 'y'.repeat(500000) }] }), /not executed:.*execve budget/);
  check((await call({ action: 'read' })).revision, untouched.revision);
  // Exercise a substantial accepted request through the actual transport.
  const large = 'x'.repeat(32000), replacement = 'y'.repeat(32000);
  await remote(`vim.api.nvim_buf_set_lines(0,0,-1,true,{string.rep('x',32000)})`);
  const largeState = await call({ action: 'read' });
  await call({ action: 'apply', path: file, revision: largeState.revision,
    operations: [{ start: 1, before: large, after: replacement }] });
  check((await call({ action: 'read' })).lines, [replacement]);
  await remote("vim.api.nvim_buf_set_lines(0,0,-1,true,{'alpha  ','beta','gamma'})");
  // getconf remains available, but nvim cannot spawn. No RPC was executed.
  const noEditor = path.join(dir, 'no-editor');
  await fs.mkdir(noEditor);
  const getconf = (await exec('which', ['getconf'])).stdout.trim();
  await fs.symlink(getconf, path.join(noEditor, 'getconf'));
  await rejects(() => editorRequest({ action: 'read' }, undefined, { ...env, PATH: noEditor }), /not executed:.*ENOENT/);
  await remote("vim.api.nvim_buf_set_lines(0, 1, 2, true, {'LIVE beta'})");
  let s = await call({ action: 'read' });
  check(s.lines, ['alpha  ', 'LIVE beta', 'gamma']);
  check(await fs.readFile(file, 'utf8'), 'alpha  \nbeta\ngamma\n');
  check(s.modified, true);
  const diff = await call({ action: 'diff', path: file, revision: s.revision });
  assert.match(diff.diff, /\+LIVE beta/); checks++;
  check((await call({ action: 'read' })).cursor, s.cursor);
  await remote("require('ipe.pi').capture(false)");
  check((await call({ action: 'read' })).selection.fresh, true);
  await remote("vim.cmd('normal! ggVj'); require('ipe.pi').capture(true); vim.cmd('normal! ' .. string.char(27))");
  check((await call({ action: 'read' })).selection.first, 1);
  check((await call({ action: 'read' })).selection.last, 2);
  const initial = s.revision;
  const seq = Number(await remote('vim.fn.undotree().seq_cur'));
  const applied = await call({ action: 'apply', path: file, revision: initial, operations: [
    { start: 1, before: 'alpha  ', after: 'changed  ' }, { start: 3, before: 'gamma', after: 'third\nfourth' } ] });
  check(applied.saved, false);
  check(Number(await remote('vim.fn.undotree().seq_cur')), seq + 1);
  check((await call({ action: 'read' })).lines, ['changed  ', 'LIVE beta', 'third', 'fourth']);
  check((await call({ action: 'read' })).selection.fresh, false);
  await rejects(() => call({ action: 'apply', path: file, revision: initial, operations: [{ start: 1, before: 'alpha  ', after: 'bad' }] }), /revision mismatch/);
  await remote("vim.cmd('undo')");
  check((await call({ action: 'read' })).lines, s.lines);
  s = await call({ action: 'read' });
  await rejects(() => call({ action: 'apply', path: file, revision: s.revision, operations: [
    { start: 1, before: 'alpha  ', after: 'bad' }, { start: 3, before: 'WRONG', after: 'bad' }] }), /before-text mismatch/);
  check((await call({ action: 'read' })).revision, s.revision);
  await rejects(() => call({ action: 'apply', path: file, revision: s.revision, operations: [
    { start: 1, before: 'alpha  \nLIVE beta', after: 'bad' }, { start: 2, before: 'LIVE beta', after: 'bad' }] }), /overlaps/);
  await rejects(() => editorRequest({ action: 'read' }, undefined, { ...env, IPE_PI_ID: 'wrong' }), /identity mismatch/);
  await rejects(() => editorRequest({ action: 'read' }, undefined, { ...env, NVIM: '' }), /No inherited/);
  await rejects(() => call({ action: 'save', path: '/etc/passwd', revision: s.revision }), /outside seat/);
  const backup = await call({ action: 'backup', path: file, revision: s.revision });
  check(await fs.readFile(backup.snapshot, 'utf8'), s.lines.join('\n') + '\n');
  check(await fs.readFile(file, 'utf8'), 'alpha  \nbeta\ngamma\n');
  check((await call({ action: 'backup', path: file, revision: s.revision })).result, 'unchanged');
  check((await call({ action: 'save', path: file, revision: s.revision })).saved, true);
  check(await fs.readFile(file, 'utf8'), s.lines.join('\n') + '\n');
  if (process.env.PI_IPE_NATIVE_BIN) {
    const agent = path.join(dir, 'agent');
    await fs.mkdir(path.join(agent, 'extensions'), { recursive: true });
    await fs.copyFile(path.join(source, '.config/pi/ipe-client.mjs'), path.join(agent, 'ipe-client.mjs'));
    await fs.copyFile(path.join(source, '.config/pi/extensions/ipe.ts'), path.join(agent, 'extensions/ipe.ts'));
    let protocolError;
    const server = http.createServer(async (req, res) => {
      try {
        let raw = ''; for await (const part of req) raw += part;
        const body = JSON.parse(raw);
        assert(body.tools.some(t => t.function?.name === 'ipe_editor'));
        const values = body.messages.filter(m => m.role === 'tool').map(m => {
          const text = typeof m.content === 'string' ? m.content : m.content.map(x => x.text || '').join('\n');
          return JSON.parse(text.slice(text.indexOf('{')));
        });
        const step = values.length;
        let args;
        if (step === 0 || step === 2 || step === 4) args = { action: 'read' };
        else if (step === 1) args = { action: 'apply', path: file, revision: values[0].revision,
          operations: [{ start: 2, before: 'LIVE beta', after: 'PI native edit  ' }] };
        else if (step === 3) {
          assert.equal(values[2].lines[1], 'PI native edit  ');
          assert.equal(values[2].modified, true);
          assert.equal(await fs.readFile(file, 'utf8'), 'alpha  \nLIVE beta\ngamma\n');
          args = { action: 'save', path: file, revision: values[2].revision };
        } else {
          assert.equal(values[4].modified, false);
          assert.equal(values[4].lines[1], 'PI native edit  ');
        }
        const delta = args ? { role: 'assistant', tool_calls: [{ index: 0, id: `ipe-${step}`, type: 'function',
          function: { name: 'ipe_editor', arguments: JSON.stringify(args) } }] } : { role: 'assistant', content: 'IPE_NATIVE_DONE' };
        res.writeHead(200, { 'Content-Type': 'text/event-stream' });
        const base = { id: 'ipe-fixture', object: 'chat.completion.chunk', created: 1, model: 'fixture' };
        for (const chunk of [ { ...base, choices: [{ index: 0, delta, finish_reason: null }] },
          { ...base, choices: [{ index: 0, delta: {}, finish_reason: args ? 'tool_calls' : 'stop' }] },
          { ...base, choices: [], usage: { prompt_tokens: 1, completion_tokens: 1, total_tokens: 2 } } ]) res.write(`data: ${JSON.stringify(chunk)}\n\n`);
        res.end('data: [DONE]\n\n');
      } catch (error) { protocolError = error; res.writeHead(500); res.end('fixture assertion failed'); }
    });
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    try {
      await fs.writeFile(path.join(agent, 'models.json'), JSON.stringify({ providers: { qualification: {
        baseUrl: `http://127.0.0.1:${server.address().port}/v1`, apiKey: 'fixture-only', api: 'openai-completions',
        models: [{ id: 'fixture', name: 'IPE fixture', reasoning: false, input: ['text'], contextWindow: 128000, maxTokens: 8192,
          cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 } }] } } }));
      const pending = exec(process.env.PI_IPE_NATIVE_BIN, ['--provider', 'qualification', '--model', 'fixture',
        '--mode', 'json', '--print', '--no-session', '--no-mcp', 'ipe-flow'],
        { env: { ...env, PI_CODING_AGENT_DIR: agent, PI_OFFLINE: '1' }, cwd: dir, timeout: 60000, maxBuffer: 8000000 });
      pending.child.stdin.end(); // Pi consumes non-TTY stdin before starting.
      const native = await pending;
      await fs.writeFile(path.join(dir, 'native-pi.jsonl'), native.stdout);
      await fs.writeFile(path.join(dir, 'native-pi.stderr'), native.stderr);
      if (protocolError) throw protocolError;
      assert.match(native.stdout, /IPE_NATIVE_DONE/);
      const events = native.stdout.split('\n').filter(x => x.startsWith('{')).map(x => JSON.parse(x)).filter(x => x.type === 'tool_execution_end');
      check(events.length, 5);
      check(events.every(x => x.toolName === 'ipe_editor' && !x.result.isError), true);
      check(await fs.readFile(file, 'utf8'), 'alpha  \nPI native edit  \ngamma\n');
      // Same actual Pi tool flow inside Neovim's native retained terminal.
      await remote("vim.api.nvim_buf_set_lines(0,0,-1,true,{'alpha  ','LIVE beta','gamma'}); vim.cmd('silent write')");
      const paneCommand = [process.env.PI_IPE_NATIVE_BIN, '--provider', 'qualification', '--model', 'fixture',
        '--mode', 'json', '--print', '--no-session', '--no-mcp', 'ipe-flow'];
      await remote(`vim.env.PI_CODING_AGENT_DIR = ${JSON.stringify(agent)}; require('ipe.pi').command = vim.json.decode(${JSON.stringify(JSON.stringify(paneCommand))}); require('ipe.pi').reveal()`);
      for (let i = 0; await remote("require('ipe.pi').alive()") === 'true'; i++) {
        if (i > 500) throw new Error('Native Pi terminal failed to exit');
        await new Promise(r => setTimeout(r, 50));
      }
      if (protocolError) throw protocolError;
      check(await fs.readFile(file, 'utf8'), 'alpha  \nPI native edit  \ngamma\n');
      const paneText = await remote("table.concat(vim.api.nvim_buf_get_lines(require('ipe.pi').pane.buf,0,-1,true),'\\n')");
      assert.match(paneText.replace(/\n/g, ''), /IPE_NATIVE_DONE/); checks++;
      await fs.writeFile(path.join(dir, 'native-pane.txt'), paneText);
      await remote("vim.api.nvim_set_current_win(require('ipe.pi').win)");
      console.log('PASS actual Pi extension read/apply/read/separate-save/read with deterministic local provider; no real-model claim');
    } finally { await new Promise(resolve => server.close(resolve)); }
  }
  // Seats: the writing Pi's whole frame is the writing brief plus the seat,
  // with no context files or skills; the project's seats come first.
  const root = await fs.realpath(dir);
  const command = async () => JSON.parse(await remote("vim.json.encode(require('ipe.pi').command)"));
  await remote("require('ipe.pi').use_seat('companion')"); // the native flow above replaced the command
  let frame = await command();
  check(frame.slice(0, 4), ['pi', '--no-context-files', '--no-skills', '--system-prompt']);
  check(frame[4], path.join(source, '.config/ipe-pi/writing.md'));
  check(frame[6], path.join(source, '.config/ipe-pi/seats/companion.md'));
  check(frame.slice(7), ['--skill', path.join(source, '.config/ipe-pi/skills')]); // skills: the IPE's only
  await fs.mkdir(path.join(dir, '.ipe/seats'), { recursive: true });
  await fs.writeFile(path.join(dir, '.ipe/seats/companion.md'), 'project companion\n');
  await fs.writeFile(path.join(dir, '.ipe/seats/scene.md'), 'scene\n');
  await fs.mkdir(path.join(dir, '.ipe/skills'), { recursive: true });
  await remote("require('ipe.pi').use_seat('companion')");
  frame = await command();
  check(frame[6], path.join(root, '.ipe/seats/companion.md'));
  check(frame.slice(7), ['--skill', path.join(source, '.config/ipe-pi/skills'), '--skill', path.join(root, '.ipe/skills')]);
  check(JSON.parse(await remote("vim.json.encode(vim.fn.sort(require('ipe.pi').seats()))")), ['companion', 'scene']);
  assert.match(await remote("select(2, pcall(require('ipe.pi').use_seat, 'nope'))"), /no seat named nope/); checks++;
  assert.match(await remote("select(2, pcall(require('ipe.pi').use_seat, '../x'))"), /seat names are/); checks++;
  check(await remote("require('ipe.pi').seat"), 'companion');
  // A friction note lands in the mechanic's inbox with where it came from.
  const note = await remote("require('ipe.pi').friction('the pane hid my cursor')");
  check(path.dirname(note), path.join(dir, 'data/ipe-pi/friction'));
  const noteText = await fs.readFile(note, 'utf8');
  assert.match(noteText, /^the pane hid my cursor\n/); checks++;
  assert.match(noteText, /Seat: companion/); checks++;
  check(await remote("tostring((require('ipe.pi').friction('  ')))"), 'nil');
  // One command with verbs, and a key per verb under the leader.
  check(JSON.parse(await remote("vim.json.encode(vim.fn.getcompletion('Ipe s', 'cmdline'))")), ['seat', 'sites']);
  await remote("vim.api.nvim_input(':ipe note lowercase<CR>')");
  for (let i = 0; (await fs.readdir(path.join(dir, 'data/ipe-pi/friction'))).length < 2; i++) {
    if (i > 100) throw new Error(':ipe did not become :Ipe');
    await new Promise(r => setTimeout(r, 30));
  }
  checks++;
  check(JSON.parse(await remote("vim.json.encode(vim.fn.sort(vim.fn.getcompletion('Ipe seat ', 'cmdline')))")), ['companion', 'scene']);
  assert.match(await remote("select(2, pcall(vim.cmd, 'Ipe nope'))"), /no verb nope/); checks++;
  await remote("vim.cmd('Ipe note from the command')");
  const notes = await fs.readdir(path.join(dir, 'data/ipe-pi/friction'));
  check(notes.length, 3);
  check(JSON.parse(await remote("vim.json.encode(vim.tbl_map(function(k) return vim.fn.maparg(',' .. k, 'n', false, true).desc end, {'p','m','s','n','?','b','o'}))")),
    ['Pi pane, with this line', 'mechanic pane', 'prose sites: show or clear', 'note to the mechanic', 'IPE guide', 'back up now', 'Spelling']);
  check(await remote("vim.fn.maparg(',p', 'x', false, true).desc"), 'Pi pane, with the selected lines');
  check(JSON.parse(await remote("vim.json.encode(vim.tbl_filter(function(c) return c:match('^Ipe') end, vim.tbl_keys(vim.api.nvim_get_commands({}))))")), ['Ipe']);
  // Pi's marks: margin notes that change nothing; a new set replaces the last.
  await remote("vim.api.nvim_buf_set_lines(0,0,-1,true,{'one','two','three'})");
  s = await call({ action: 'read' });
  check((await call({ action: 'mark', marks: [{ line: 1, message: 'flat verb' }, { line: 3, message: 'echoes line 1' }] })).marked, 2);
  const piMarks = "vim.json.encode(vim.tbl_map(function(d) return {d.lnum, d.message, d.source} end, vim.diagnostic.get(0, {namespace = vim.api.nvim_get_namespaces()['ipe-pi-marks']})))";
  check(JSON.parse(await remote(piMarks)), [[0, 'flat verb', 'pi'], [2, 'echoes line 1', 'pi']]);
  check((await call({ action: 'read' })).revision, s.revision); // marks never change the text
  await call({ action: 'mark', path: file, marks: [{ line: 2, message: 'only this' }] });
  check(JSON.parse(await remote(piMarks)), [[1, 'only this', 'pi']]);
  await rejects(() => call({ action: 'mark', marks: [{ line: 9, message: 'past the end' }] }), /invalid mark/);
  await call({ action: 'mark', marks: [] });
  check(JSON.parse(await remote(piMarks)), []);
  // The key guide counts typed keys: ciw once (not i or w), a run of l moves
  // w to the front with a hint; Enter-style toggles mark known, then learning again.
  await remote("vim.api.nvim_buf_set_lines(0,0,-1,true,{'one two three four five six seven eight'}); vim.api.nvim_win_set_cursor(0,{1,0})");
  await remote("vim.api.nvim_input('ciwX<Esc>llllll')");
  const lesson = async k => JSON.parse(await remote(`vim.json.encode(require('ipe.guide').data.lessons[${JSON.stringify(k)}])`));
  for (let i = 0; (await lesson('ciw')).n !== 1 || !(await lesson('w')).nudged; i++) {
    if (i > 100) throw new Error('guide did not count ciw');
    await new Promise(r => setTimeout(r, 30));
  }
  check([(await lesson('i')).n, (await lesson('w')).n], [0, 0]);
  assert.match(await remote("require('ipe.guide').status()"), /^learning w {2}/); checks++;
  await remote("require('ipe.guide').know('ciw')");
  check((await lesson('ciw')).known, true);
  await remote("require('ipe.guide').know('ciw')");
  check([(await lesson('ciw')).known, (await lesson('ciw')).n], [false, 0]);
  const saved = JSON.parse(await fs.readFile(path.join(dir, 'data/ipe-pi/guide.json'), 'utf8'));
  check(saved.lessons.ciw.known, false);
  // A lesson Pi or the writer added comes first; the writing Pi knows the file.
  const added = await remote("require('ipe.pi').env().IPE_GUIDE_LESSONS");
  check(added, path.join(dir, 'data/ipe-pi/guide-lessons'));
  await fs.writeFile(added, 'gx\topen the link under the cursor\n');
  const guideBuf = await remote("require('ipe.guide').open()");
  check(await remote("require('ipe.guide').all()[1].keys"), 'gx');
  assert.match(await remote(`table.concat(vim.api.nvim_buf_get_lines(${guideBuf},0,-1,true),' | ')`), /Learning now.*gx +open the link/); checks++;
  await remote("vim.cmd('close')");
  // prose's sites show in the page as hints (byte columns), and clear on the second press.
  await remote("vim.api.nvim_buf_set_lines(0,0,-1,true,{'It turned — like a kite.'})");
  check(await remote("require('ipe.pi').prose()"), '2');
  check(JSON.parse(await remote("vim.json.encode(vim.tbl_map(function(d) return {d.col, d.message} end, vim.diagnostic.get(0)))")),
    [[10, 'dash: —'], [14, 'like: like a']]);
  check(await remote("require('ipe.pi').prose()"), '0');
  check(await remote("#vim.diagnostic.get(0)"), '0');
  // The edit log: on write, each applied edit with what the writer kept. The
  // first edit adds a line, so the second is found one line further down.
  await remote("vim.api.nvim_buf_set_lines(0,0,-1,true,{'one','two','three'})");
  s = await call({ action: 'read' });
  await call({ action: 'apply', path: file, revision: s.revision, model: 'fixture/m', operations: [
    { start: 1, before: 'one', after: 'ONE\nONE more' }, { start: 3, before: 'three', after: 'THREE' }] });
  await remote("vim.api.nvim_buf_set_text(0, 3, 0, 3, 5, {'Three, mine'}); vim.cmd('silent write')");
  const logged = (await fs.readFile(path.join(dir, 'data/ipe-pi/edits.jsonl'), 'utf8')).trim().split('\n').map(x => JSON.parse(x)).slice(-2);
  check(logged.map(e => [e.before, e.proposed, e.kept, e.model, e.seat]), [
    ['one', 'ONE\nONE more', 'ONE\nONE more', 'fixture/m', 'companion'],
    ['three', 'THREE', 'Three, mine', 'fixture/m', 'companion']]);
  await remote("vim.cmd('silent write')");
  check((await fs.readFile(path.join(dir, 'data/ipe-pi/edits.jsonl'), 'utf8')).trim().split('\n').length >= 2, true);
  const lines = (await fs.readFile(path.join(dir, 'data/ipe-pi/edits.jsonl'), 'utf8')).trim().split('\n');
  check(JSON.parse(lines.at(-1)).kept, 'Three, mine'); // a second write logs nothing new
  // The mechanic pane: from home, with the inbox and log, and no access to the page.
  await remote(`require('ipe.pi').mechanic.command = {'/bin/sh', '-c', '[ -n "$IPE_PI_ID" ] && echo LEAK; echo "MECH $IPE_FRICTION $IPE_LOG $(pwd)"; sleep 30'}; vim.cmd('Ipe mechanic')`);
  let mech = '';
  for (let i = 0; !mech.includes('MECH'); i++) {
    if (i > 200) throw new Error('mechanic pane printed nothing');
    await new Promise(r => setTimeout(r, 30));
    mech = await remote("table.concat(vim.api.nvim_buf_get_lines(require('ipe.pi').mechanic.pane.buf,0,-1,true),'')");
  }
  check(mech.includes('LEAK'), false);
  assert(mech.replace(/\s/g, '').includes(`MECH${path.join(dir, 'data/ipe-pi/friction')}${path.join(dir, 'data/ipe-pi/edits.jsonl')}${process.env.HOME}`), mech); checks++;
  check(await remote("tostring(require('ipe.pi').alive())"), 'false'); // the writer's pane is separate
  await remote("local m = require('ipe.pi').mechanic; vim.fn.jobstop(m.pane.job); vim.api.nvim_win_close(m.pane.win, true); vim.api.nvim_set_current_win(require('ipe.pi').win)");
  await remote("vim.api.nvim_buf_set_lines(0, 0, -1, true, {'---', 'state: locked', '---', 'protected', '[EDIT]', 'editable'})");
  s = await call({ action: 'read' });
  await rejects(() => call({ action: 'apply', path: file, revision: s.revision, operations: [{ start: 4, before: 'protected', after: 'bad' }] }), /locked span/);
  await call({ action: 'apply', path: file, revision: s.revision, operations: [{ start: 6, before: 'editable', after: 'allowed' }] }); checks++;
  await remote("vim.api.nvim_buf_set_lines(0, 4, 5, true, {'inline [EDIT] mention'})");
  s = await call({ action: 'read' });
  await rejects(() => call({ action: 'apply', path: file, revision: s.revision, operations: [{ start: 6, before: 'allowed', after: 'bad' }] }), /locked span/);
  // Failure to write a named new file retains the dirty buffer.
  const missing = path.join(dir, 'missing', 'page.md');
  await remote(`vim.cmd('enew'); vim.api.nvim_buf_set_name(0, ${JSON.stringify(missing)}); vim.api.nvim_buf_set_lines(0,0,-1,true,{'retained'})`);
  s = await call({ action: 'read' });
  await rejects(() => call({ action: 'save', path: missing, revision: s.revision }), /save failed; live edits retained/);
  check((await call({ action: 'read' })).lines, ['retained']);
  await remote("vim.cmd('enew')");
  check((await call({ action: 'read' })).path, '');
  await rejects(() => call({ action: 'apply', path: '', revision: s.revision, operations: [] }), /named buffer required/);
  // Real native terminal lifecycle, not buffer-name or stubbed liveness.
  await remote("require('ipe.pi').command = {'/bin/sh','-c','sleep 30'}; require('ipe.pi').reveal()");
  check(await remote("require('ipe.pi').alive()"), 'true');
  const job = await remote("require('ipe.pi').pane.job");
  await remote("require('ipe.pi').toggle(); require('ipe.pi').reveal()");
  check(await remote("require('ipe.pi').pane.job"), job);
  await remote("vim.fn.jobstop(require('ipe.pi').pane.job); vim.wait(2000,function() return not require('ipe.pi').alive() end); require('ipe.pi').reveal()");
  assert.notEqual(await remote("require('ipe.pi').pane.job"), job); checks++;
  check((await call({ action: 'read' })).path, ''); // terminal focus still reads primary
  await remote("vim.fn.jobstop(require('ipe.pi').pane.job)");
  // Explicit identity never crosses a symlink escape, even for nonexistent files.
  const outside = await fs.mkdtemp(path.join(os.tmpdir(), 'pi-ipe-outside-'));
  await fs.symlink(outside, path.join(dir, 'escape'));
  await rejects(() => call({ action: 'save', path: path.join(dir, 'escape', 'new.md'), revision: s.revision }), /outside seat/);
  const bytesFile = path.join(dir, 'bytes.md');
  const bytes = 'left  \r\nright\t';
  await fs.writeFile(bytesFile, bytes);
  await remote(`vim.api.nvim_set_current_win(require('ipe.pi').win); vim.cmd('edit ' .. vim.fn.fnameescape(${JSON.stringify(bytesFile)}))`);
  s = await call({ action: 'read' });
  check(s.endofline, false);
  check(s.fileformat, 'dos');
  await call({ action: 'save', path: bytesFile, revision: s.revision });
  check(await fs.readFile(bytesFile, 'utf8'), bytes);
  await remote("vim.api.nvim_buf_set_lines(0,1,2,true,{'unsaved recovery'})");
  s = await call({ action: 'read' });
  const recover = await call({ action: 'backup', path: bytesFile, revision: s.revision });
  check(await fs.readFile(bytesFile, 'utf8'), bytes);
  check(await fs.readFile(recover.snapshot, 'utf8'), 'left  \nunsaved recovery\n');
  assert.match(await fs.readFile(recover.log, 'utf8'), /unsaved recovery/); checks++;
  check((await fs.stat(recover.snapshot)).mode & 0o777, 0o600);
  await remote("vim.cmd('enew'); vim.api.nvim_buf_set_lines(0,0,-1,true,{'unnamed'})");
  s = await call({ action: 'read' });
  await rejects(() => call({ action: 'backup', path: '', revision: s.revision }), /named buffer required/);
  await remote("vim.api.nvim_win_close(require('ipe.pi').win,true)");
  await rejects(() => call({ action: 'read' }), /primary editor window closed/);
  await rejects(() => call({ action: 'save', path: bytesFile, revision: s.revision }), /primary editor window closed/);
  // Production one-command launcher, with a harmless retained cat in place of Pi.
  // Actual Pi protocol-in-terminal is tested above when PI_IPE_NATIVE_BIN is set.
  const launchPage = path.join(dir, 'launch.md'), launchSocket = path.join(dir, 'launch.sock');
  await fs.writeFile(launchPage, 'launcher page  \n');
  await fs.mkdir(path.join(dir, 'bin'));
  await fs.writeFile(path.join(dir, 'bin/pi'), '#!/bin/sh\nexec cat\n', { mode: 0o700 }); // Pi's flags ignored
  const launched = spawn('/bin/sh', [path.join(source, '.local/bin/openbsd/ipe-pi'), '-s', 'scene', '--headless', '--listen', launchSocket, launchPage],
    { env: { ...env, PATH: path.join(dir, 'bin') + ':' + env.PATH }, cwd: dir, stdio: ['pipe', 'pipe', 'pipe'] });
  let launchError = ''; launched.stderr.on('data', x => { launchError += x; });
  const probe = code => exec('nvim', ['--server', launchSocket, '--remote-expr', `luaeval(${JSON.stringify(code)})`], { env });
  try {
    for (let i = 0; ; i++) {
      try { if ((await probe("require('ipe.pi').alive()")).stdout.trim() === 'true') break; } catch {}
      if (i > 100 || launched.exitCode !== null) throw new Error('launcher failed: ' + launchError);
      await new Promise(r => setTimeout(r, 30));
    }
    check(await fs.realpath((await probe("vim.api.nvim_buf_get_name(vim.api.nvim_win_get_buf(require('ipe.pi').win))")).stdout.trim()), await fs.realpath(launchPage));
    check(await fs.readFile(launchPage, 'utf8'), 'launcher page  \n');
    check((await probe("require('ipe.pi').seat")).stdout.trim(), 'scene');
  } finally {
    try { await probe("vim.cmd('qa!')"); } catch {}
    if (launched.exitCode === null) await new Promise(resolve => { launched.once('exit', resolve); setTimeout(() => { launched.kill('SIGTERM'); resolve(); }, 3000).unref(); });
  }
  console.log(`PASS ${checks} real-editor IPC/transaction/lock/backup/save/refusal/pane assertions`);
  console.log(`Evidence scratch retained: ${dir}`);
} finally {
  try { await remote("vim.cmd('qa!')"); } catch {}
  if (child.exitCode === null) await new Promise(resolve => { child.once('exit', resolve); setTimeout(() => { child.kill('SIGTERM'); resolve(); }, 3000).unref(); });
  if (child.exitCode && !process.exitCode) console.error(stderr);
}
