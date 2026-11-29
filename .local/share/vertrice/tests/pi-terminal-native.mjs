import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { spawnSync } from 'node:child_process';
import { admittedProject } from '../../openbsd/pi/portable/admission.mjs';
import { prepareRuntime } from '../../openbsd/pi/portable/patch-runtime.mjs';
import { hash, memberName, inventory, artifactClosure } from '../../openbsd/pi/portable/integrity.mjs';
const repo = path.resolve(import.meta.dirname, '../../../..');
const here = path.join(repo, '.local/share/openbsd/pi/portable');
const pristine = process.argv[2];
assert(pristine && path.isAbsolute(pristine));
const lock = JSON.parse(fs.readFileSync(here + '/dependencies.json'));
for (const key of ['NODE_OPTIONS', 'NODE_PATH', 'PI_PACKAGE_DIR', 'ESBUILD_BINARY_PATH']) assert(!process.env[key], 'inherited injection: ' + key);
const admitted = admittedProject(pristine, lock.acquisition.pristine, here);
const recipe = fs.readFileSync(here + '/runtime-patches.json');
assert.equal(hash(recipe), lock.runtimePatchesSha256);
const trial = fs.mkdtempSync(path.join(os.tmpdir(), 'pi-terminal-native-'));
try {
  const runtime = trial + '/runtime';
  fs.mkdirSync(trial + '/home', { mode: 0o700 });
  fs.writeFileSync(trial + '/home/auth.json', '{}\n', { mode: 0o600, flag: 'wx' });
  const delta = prepareRuntime(pristine, lock, JSON.parse(recipe), trial + '/home/auth.json', here);
  const expected = new Map(admitted.members.map(item => [item.path, item]));
  for (const item of delta) {
    memberName(item.path);
    expected.set(item.path, { path: item.path, sha256: item.output, mode: item.mode });
  }
  fs.cpSync(pristine, runtime, { recursive: true, verbatimSymlinks: true });
  for (const item of delta) {
    const file = runtime + '/' + item.path;
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, item.bytes, { mode: item.mode });
  }
  const members = inventory(runtime);
  artifactClosure(runtime, members);
  assert.deepEqual(members.slice().sort((a, b) => a.path.localeCompare(b.path)), [...expected.values()].sort((a, b) => a.path.localeCompare(b.path)));
  assert.deepEqual(inventory(pristine), admitted.members);
  const env = { PATH: '/usr/local/bin:/usr/bin:/bin', HOME: trial + '/home', PI_CODING_AGENT_DIR: trial + '/agent', PI_OFFLINE: '1', PI_SKIP_VERSION_CHECK: '1', PI_TELEMETRY: '0' };
  for (const item of delta) {
    if (!item.path.endsWith('.js') && !item.path.endsWith('.mjs')) continue;
    const result = spawnSync(process.execPath, ['--check', runtime + '/' + item.path], { env, encoding: 'utf8', timeout: 30000 });
    assert.equal(result.status, 0, result.stderr);
  }
  const reset = '\x1b[?1000l\x1b[?1002l\x1b[?1003l\x1b[?1004l\x1b[?1006l\x1b[?1049l';
  for (const [name, module] of [
    ['modular', '@earendil-works/pi-tui/dist/tui-main-screen.js'],
    ['bundled', '@earendil-works/pi-coding-agent/dist/bundle/chunks/chunk-X26YOAEH.js'],
  ]) {
    const program = `
import assert from 'node:assert/strict';
import {TuiMainScreen} from ${JSON.stringify(pathToFileURL(runtime + '/node_modules/' + module).href)};
const writes=[];
Object.defineProperty(process.stdin,'isTTY',{value:true,configurable:true});
Object.defineProperty(process.stdout,'isTTY',{value:true,configurable:true});
const terminal={columns:80,rows:24,write:text=>writes.push(text),start(){writes.push('terminal-start')},hideCursor(){},stop(){}};
const first=new TuiMainScreen(terminal,false);
first.beforeTerminalStart=()=>writes.push('before-start');
first.queryCellSize=first.requestRender=()=>{};
first.start();
const second=new TuiMainScreen(terminal,false);
second.beforeTerminalStart=()=>writes.push('fullscreen-enter');
second.queryCellSize=second.requestRender=()=>{};
second.start();second.start();
assert.equal(writes.filter(x=>x===${JSON.stringify(reset)}).length,1);
assert(writes.indexOf(${JSON.stringify(reset)})<writes.indexOf('before-start'));
assert(writes.indexOf('before-start')<writes.indexOf('terminal-start'));
process.removeAllListeners('exit');process.removeAllListeners('SIGTSTP');
console.log('PASS actual ${name} shared TUI startup ordering and one-shot');
`;
    const result = spawnSync(process.execPath, ['--input-type=module', '-e', program], {
      env,
      encoding: 'utf8', timeout: 60000,
    });
    assert.equal(result.status, 0, result.stderr + result.stdout);
    process.stdout.write(result.stdout);
  }
  if (process.argv[3] === '--pty') {
    const result = spawnSync('/usr/local/bin/python3', [path.join(repo, '.local/share/vertrice/tests/pi-terminal-pty.py'), runtime, path.join(repo, '.local/bin/openbsd/pi'), trial + '/home/auth.json'], { env, stdio: 'inherit' });
    assert.ifError(result.error);
    assert.equal(result.status, 0, 'actual native CLI PTY checks');
  }
  console.log('PASS admitted pristine patch preparation, patched syntax and native TUI modules; no provider or activation');
} finally {
  fs.rmSync(trial, { recursive: true, force: true });
}
