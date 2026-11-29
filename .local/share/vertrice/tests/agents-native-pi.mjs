import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import net from 'node:net';
import tls from 'node:tls';
import http from 'node:http';
import https from 'node:https';
import { syncBuiltinESMExports } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { spawnSync } from 'node:child_process';

const self = fileURLToPath(import.meta.url);
const repo = path.resolve(path.dirname(self), '../../../..');
const pkgArg = process.argv[2];
if (!pkgArg) {
  console.error('SKIP: installed Pi 1.6.0 package directory required; no acquisition attempted');
  process.exit(77);
}
const pkg = path.resolve(pkgArg);
const mode = process.argv[3];
let checks = 0;
const check = fn => { fn(); checks++; };
const row = value => JSON.parse(JSON.stringify({ task: value.task, revision: value.revision, file: value.file }));
const put = (file, text) => {
  fs.mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 });
  fs.writeFileSync(file, text, { mode: 0o600 });
};
if (!mode) {
  const tmp = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'agents-native-pi-')));
  const home = path.join(tmp, 'home'), cwd = path.join(home, 'project');
  fs.mkdirSync(cwd, { recursive: true, mode: 0o700 });
  const env = {
    PATH: `${path.dirname(process.execPath)}:/bin:/usr/bin`, HOME: home,
    TMPDIR: tmp, PI_CODING_AGENT_DIR: path.join(home, 'profile'), PI_OFFLINE: '1',
    XDG_CONFIG_HOME: path.join(home, '.config'), XDG_DATA_HOME: path.join(home, '.local/share'),
    XDG_CACHE_HOME: path.join(home, '.cache'),
    PI_CODING_AGENT_SESSION_DIR: path.join(home, '.agents/sessions/pi'),
  };
  try {
    for (const phase of ['create', 'reopen']) {
      const result = spawnSync(process.execPath, [self, pkg, phase], {
        cwd, env, encoding: 'utf8', timeout: 60000, maxBuffer: 1024 * 1024,
      });
      assert.equal(result.status, 0, `${phase}: ${result.stderr}\n${result.stdout}`);
      const report = JSON.parse(result.stdout);
      assert.equal(report.phase, phase);
      checks += report.checks;
    }
    console.log(`PASS ${checks} actual Pi 1.6.0 native loader/Jiti, shared prompt/skill, work_task/CLI and second-process exact-ID persistence assertions; provider requests, generation launch and OS network sandbox untested`);
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
} else {
  assert(['create', 'reopen'].includes(mode));
  const forbidden = () => { throw Error('Network forbidden in native Pi qualification'); };
  globalThis.fetch = forbidden;
  net.connect = net.createConnection = tls.connect = forbidden;
  net.Socket.prototype.connect = forbidden;
  http.request = http.get = https.request = https.get = forbidden;
  syncBuiltinESMExports();
  const home = process.env.HOME, cwd = process.cwd(), agentDir = process.env.PI_CODING_AGENT_DIR;
  const sessionDir = process.env.PI_CODING_AGENT_SESSION_DIR;
  const evidence = path.join(home, 'evidence.json');
  const metadata = JSON.parse(fs.readFileSync(path.join(pkg, 'package.json'), 'utf8'));
  check(() => assert.equal(metadata.name, '@earendil-works/pi-coding-agent'));
  check(() => assert.equal(metadata.version, '1.6.0'));
  const { DefaultResourceLoader, SettingsManager, SessionManager, ExtensionRunner, wrapRegisteredTool, createReadTool } =
    await import(pathToFileURL(path.resolve(pkg, metadata.main)));
  if (mode === 'reopen') {
    const saved = JSON.parse(fs.readFileSync(evidence, 'utf8'));
    check(() => assert.notEqual(saved.pid, process.pid));
    const found = SessionManager.findById(cwd, saved.id, sessionDir);
    check(() => assert.equal(found, saved.file));
    const reopened = SessionManager.open(found, sessionDir);
    check(() => assert.equal(reopened.getSessionId(), saved.id));
    check(() => assert.equal(reopened.getSessionFile(), saved.file));
    check(() => assert.equal(reopened.getCwd(), cwd));
    check(() => assert(reopened.getEntries().some(e => e.type === 'message' && e.message.role === 'user' && e.message.content === 'NATIVE-PERSISTED-USER')));
    check(() => assert(reopened.getEntries().some(e => e.type === 'custom' && e.customType === 'native-work-evidence' && e.data.task === saved.task)));
  } else {
    const ownerFile = path.join(home, '.agents/AGENTS.md');
    const skillFile = path.join(home, '.agents/skills/durable-work/SKILL.md');
    const skillBody = fs.readFileSync(path.join(repo, '.local/share/vertrice-agents/templates/skills/durable-work/SKILL.md'), 'utf8') + '\nNATIVE-SKILL-BODY\n';
    put(ownerFile, 'NATIVE-SHARED-OWNER\n');
    put(skillFile, skillBody);
    put(path.join(agentDir, 'AGENTS.md'), 'NATIVE-GLOBAL\n');
    put(path.join(cwd, 'AGENTS.md'), 'NATIVE-PROJECT\n');
    put(path.join(agentDir, 'APPEND_SYSTEM.md'), 'NATIVE-APPEND\n');
    const extensions = [
      path.join(repo, '.config/pi/extensions/shared-instructions.mjs'),
      path.join(repo, '.config/pi/extensions/work.ts'),
    ];
    const loader = new DefaultResourceLoader({
      cwd, agentDir, settingsManager: SettingsManager.inMemory({}, { projectTrusted: true }),
      additionalExtensionPaths: extensions, additionalSkillPaths: [path.dirname(path.dirname(skillFile))],
      noThemes: true, noPromptTemplates: true,
    });
    await loader.reload();
    const loaded = loader.getExtensions();
    check(() => assert.deepEqual(loaded.errors, []));
    check(() => assert.deepEqual(loaded.extensions.map(e => e.path).sort(), extensions.slice().sort()));
    for (const extension of extensions)
      check(() => assert.equal(loaded.extensions.filter(e => e.path === extension).length, 1));
    const skills = loader.getSkills();
    check(() => assert.deepEqual(skills.diagnostics, []));
    check(() => assert.equal(skills.skills.length, 1));
    check(() => assert.equal(skills.skills[0].name, 'durable-work'));
    check(() => assert.equal(skills.skills[0].filePath, skillFile));
    const session = SessionManager.create(cwd, sessionDir);
    const runner = new ExtensionRunner(loaded.extensions, loaded.runtime, cwd, session);
    const errors = [];
    runner.onError(error => errors.push(error));
    await runner.emit({ type: 'session_start' });
    check(() => assert.equal(process.env.VERTRICE_SESSION_ID, session.getSessionId()));
    check(() => assert.equal(process.env.VERTRICE_SESSION_PID, String(process.pid)));
    put(ownerFile, 'LATER-OWNER-EDIT\n');
    const options = { cwd, contextFiles: loader.getAgentsFiles().agentsFiles, skills: skills.skills,
      customPrompt: loader.getSystemPrompt(), appendSystemPrompt: loader.getAppendSystemPrompt().join('\n\n') };
    for (let i = 0; i < 2; i++) {
      const result = await runner.emitBeforeAgentStart({ messageType: 'user', prompt: 'fixture' }, options);
      const prompt = result.systemPromptOptions.forceSystemPrompt;
      for (const text of ['NATIVE-SHARED-OWNER', 'NATIVE-GLOBAL', 'NATIVE-PROJECT', 'NATIVE-APPEND', '<name>durable-work</name>'])
        check(() => assert.equal(prompt.split(text).length - 1, 1));
      check(() => assert(!prompt.includes('LATER-OWNER-EDIT')));
      check(() => assert(!prompt.includes('NATIVE-SKILL-BODY')));
      check(() => assert(prompt.includes(skillFile)));
    }
    const read = await createReadTool(cwd).execute('skill-read', { path: skillFile });
    check(() => assert(read.content.some(c => c.type === 'text' && c.text.includes(skillBody))));
    const registered = runner.getAllRegisteredTools().filter(t => t.definition.name === 'work_task');
    check(() => assert.equal(registered.length, 1));
    const tool = wrapRegisteredTool(registered[0], runner);
    const call = async params => {
      const result = await tool.execute('native-work', params);
      check(() => assert(!result.isError, JSON.stringify(result.details)));
      return result.details;
    };
    const cli = (...args) => {
      const result = spawnSync('/bin/sh', [path.join(repo, '.local/bin/vertrice-agents'), '--root', path.join(home, '.agents'), 'task', ...args], {
        cwd, env: { PATH: process.env.PATH, HOME: home, PI_OFFLINE: '1',
          VERTRICE_SESSION_ID: process.env.VERTRICE_SESSION_ID, VERTRICE_SESSION_PID: process.env.VERTRICE_SESSION_PID },
        encoding: 'utf8', timeout: 10000,
      });
      check(() => assert.equal(result.status, 0, result.stderr));
      return JSON.parse(result.stdout);
    };
    const created = await call({ action: 'create', title: 'Native shared task', kind: 'incubate', next_action: 'Qualify native interoperability', spent_when: 'Exact IDs and revisions verified' });
    const id = created.task.id;
    check(() => assert.deepEqual(row(cli('read', id)), row(created)));
    const active = await call({ action: 'update', id, revision: created.revision, patch: { kind: 'todo', status: 'in_progress' } });
    check(() => assert.equal(active.task.owner, session.getSessionId()));
    check(() => assert.notEqual(active.revision, created.revision));
    check(() => assert.deepEqual(row(cli('read', id)), row(active)));
    const cliUpdated = cli('update', id, active.revision, process.env.VERTRICE_SESSION_ID, JSON.stringify({ next_action: 'Read the CLI revision through native SDK' }));
    check(() => assert.notEqual(cliUpdated.revision, active.revision));
    const nativeRead = await call({ action: 'read', id });
    check(() => assert.deepEqual(row(nativeRead), row(cliUpdated)));
    const stale = await tool.execute('stale', { action: 'update', id, revision: active.revision, patch: { title: 'Stale must not apply' } });
    check(() => assert.equal(stale.isError, true));
    check(() => assert.equal(cli('read', id).revision, cliUpdated.revision));
    const released = await call({ action: 'update', id, revision: cliUpdated.revision, patch: { status: 'pending' } });
    check(() => assert.deepEqual(row(cli('read', id)), row(released)));
    check(() => assert.deepEqual(errors, []));
    session.appendMessage({ role: 'user', content: 'NATIVE-PERSISTED-USER', timestamp: Date.now() });
    session.appendCustomEntry('native-work-evidence', { task: id, revision: released.revision });
    check(() => assert(fs.statSync(session.getSessionFile()).isFile()));
    put(evidence, JSON.stringify({ pid: process.pid, id: session.getSessionId(), file: session.getSessionFile(), task: id }));
    check(() => assert(!fs.existsSync(path.join(agentDir, 'auth.json'))));
  }
  console.log(JSON.stringify({ phase: mode, checks }));
}
