// The packaged context (context-pack.mjs) and the context extension's tools.
import assert from 'node:assert/strict';
import * as fs from 'node:fs';
import * as path from 'node:path';
import * as os from 'node:os';
import { pathToFileURL } from 'node:url';
import { stripTypeScriptTypes } from 'node:module';
import { compileFunction } from 'node:vm';
import { spawnSync } from 'node:child_process';
const root = process.argv[2], agent = path.join(root, '.config/pi');
const { openPack, digest } = await import(pathToFileURL(path.join(agent, 'context-pack.mjs')));
const tmp = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'pi-context-test-')));
let checks = 0;
const check = fn => { fn(); checks++; };
const rejects = (fn, pattern) => check(() => assert.throws(fn, pattern));
try {
  const pack = openPack(agent);
  check(() => assert.equal(pack.files.length, 14));
  for (const entry of pack.files) check(() => assert.equal(digest(pack.read(entry.path).text), entry.sha256));
  check(() => assert(pack.search('verification').some(hit => hit.path === 'context/verification.md')));
  check(() => assert.equal(pack.search('zzzz-no-such-word').length, 0));
  rejects(() => pack.search('  '), /needs words/);
  rejects(() => pack.search('\x1b[2J'), /Invalid query/);
  rejects(() => pack.read('../AGENTS.md'), /manifest/);
  rejects(() => pack.read('settings.json'), /manifest/);
  const copyContext = (sourcePack, target) => {
    fs.mkdirSync(path.join(target, 'context'), { recursive: true });
    fs.writeFileSync(path.join(target, 'context/manifest.json'), JSON.stringify(sourcePack.manifest));
    for (const entry of sourcePack.files) {
      const file = path.join(target, entry.path);
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.writeFileSync(file, sourcePack.read(entry.path).text);
    }
  };
  const clone = path.join(tmp, 'pack'); copyContext(pack, clone);
  fs.writeFileSync(path.join(clone, 'unselected-private.fixture'), 'must not be copied');
  const secondClone = path.join(tmp, 'second-pack'); copyContext(openPack(clone), secondClone);
  check(() => assert(!fs.existsSync(path.join(secondClone, 'unselected-private.fixture'))));
  const changed = openPack(clone); fs.appendFileSync(path.join(clone, 'context/usage.md'), '\nchanged\n');
  rejects(() => changed.read('context/usage.md'), /changed since/);
  rejects(() => changed.search('setup'), /changed since/);
  // A symlinked file or directory is refused, never followed.
  const usage = path.join(secondClone, 'context/usage.md');
  fs.renameSync(usage, usage + '.saved'); fs.symlinkSync(usage + '.saved', usage);
  rejects(() => openPack(secondClone).read('context/usage.md'));
  fs.unlinkSync(usage); fs.renameSync(usage + '.saved', usage);
  fs.symlinkSync(secondClone, path.join(tmp, 'linked'));
  rejects(() => openPack(path.join(tmp, 'linked')), /real directory/);
  for (const name of ['.config/pi/auth.json', '.config/pi/context/private-extra.md']) {
    check(() => assert.equal(spawnSync('git', ['-C', root, 'check-ignore', '--no-index', '-q', name]).status, 0, name + ' must not enter dotfiles'));
  }
  for (const name of ['.config/pi/context-pack.mjs', '.config/pi/extensions/context.ts', '.config/pi/context/manifest.json']) {
    check(() => assert.equal(spawnSync('git', ['-C', root, 'check-ignore', '--no-index', '-q', name]).status, 1, name + ' must ship'));
  }

  // The extension's tools, loaded from source with stand-ins for Pi.
  const source = stripTypeScriptTypes(fs.readFileSync(path.join(agent, 'extensions/context.ts'), 'utf8'))
    .replace(/^import .*;\n/gm, '').replace(/^const packRoot = .*;$/m, `const packRoot = ${JSON.stringify(agent)};`).replace('export default function', 'function extension');
  const types = new Proxy({}, { get: () => (...args) => ({ args }) });
  const tools = {};
  compileFunction(source + '\nreturn extension;', ['path', 'Type', 'openPack'])(path, types, openPack)({ registerTool: tool => { tools[tool.name] = tool; } });
  const found = await tools.context_search.execute('', { query: 'verification' });
  check(() => assert(!found.isError && found.details.results.length));
  const read = await tools.context_read.execute('', { path: 'context/usage.md' });
  check(() => assert.equal(read.details.path, 'context/usage.md'));
  const denied = await tools.context_read.execute('', { path: 'auth.json' });
  check(() => assert(denied.isError));
  console.log(`PASS ${checks} context manifest, hash, path safety and tool assertions`);
} finally {
  fs.rmSync(tmp, { recursive: true, force: true }); // This test's owned scratch only.
}
