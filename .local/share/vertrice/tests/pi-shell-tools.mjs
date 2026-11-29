import assert from "node:assert/strict";
import * as fs from "node:fs";
import * as path from "node:path";
import { tmpdir } from "node:os";
import { stripTypeScriptTypes } from "node:module";
import { compileFunction } from "node:vm";
import { execFile as nativeExecFile } from "node:child_process";
import { createHash } from "node:crypto";
import { pathToFileURL } from "node:url";
import { EventEmitter } from "node:events";

const root = path.resolve(process.argv[2] || path.join(import.meta.dirname, "../../../.."));
const candidate = process.argv[3];
const sourcePath = path.join(root, ".pi/agent/extensions/shell-tools.ts");
const source = stripTypeScriptTypes(fs.readFileSync(sourcePath, "utf8"))
	.replace(/^import .*;\n/gm, "").replace("export default function", "function register");
const home = fs.mkdtempSync(path.join(tmpdir(), "pi-shell-tools-"));
const cwd = path.join(home, "scripts with spaces");
fs.mkdirSync(cwd);
const binary = path.join(home, ".local/bin/shell-lsp-oksh");
fs.mkdirSync(path.dirname(binary), { recursive: true });
const Type = { Object: value => value, String: value => value };
function load(execFile = nativeExecFile, env = { HOME: home }) {
	let tool;
	const register = compileFunction(source + "\nreturn register;", ["execFile", "path", "process", "Type"])(execFile, path, { env }, Type);
	register({ registerTool(value) { assert.equal(tool, undefined); tool = value; } });
	assert.equal(tool.name, "shell_check");
	assert.equal(tool.executionMode, "sequential");
	return tool;
}
const run = (tool, file = "-odd file.ksh", signal) => tool.execute("fixture", { path: file }, signal, { cwd });
try {
	let childClosed = false;
	const actual = load((...args) => {
		childClosed = false;
		const child = nativeExecFile(...args);
		child.once("close", () => { childClosed = true; });
		return child;
	});
	const missing = await run(actual);
	assert.equal(childClosed, true, "spawn-failure close precedes resolution");
	assert.equal(missing.details.status, "error");
	assert.equal(missing.isError, true);
	assert.match(missing.content[0].text, /explicit installation/);
	assert(!missing.content[0].text.includes("vertrice-shell-lsp-oksh"));
	const already = new AbortController(); already.abort();
	assert.equal((await run(actual, undefined, already.signal)).details.status, "cancelled");
	assert.equal((await run(load(nativeExecFile, {}))).details.status, "error");
	let invocation;
	const scripted = (error, stdout = "", stderr = "") => load((bin, args, options, callback) => {
		invocation = { bin, args, options };
		const child = new EventEmitter();
		queueMicrotask(() => { callback(error, stdout, stderr); child.emit("close"); });
		return child;
	});
	const clean = await run(scripted(null));
	assert.equal(clean.details.status, "clean");
	assert.equal(clean.isError, false);
	assert.equal(invocation.bin, binary);
	assert.deepEqual(invocation.args, ["check", "-f", "gcc", path.join(cwd, "-odd file.ksh")]);
	assert.equal(invocation.options.timeout, 30000);
	assert.equal(invocation.options.killSignal, "SIGKILL");
	assert.equal(invocation.options.maxBuffer, 1024 * 1024);
	const diagnostics = await run(scripted({ code: 1 }, "file:1:1: SL2101"));
	assert.equal(diagnostics.details.status, "diagnostics");
	assert.equal(diagnostics.isError, false);
	assert.equal(diagnostics.details.exitCode, 1);
	for (const code of [2, 3, 4, "EACCES"]) {
		const result = await run(scripted({ code, message: "denied" }, "", "failure"));
		assert.equal(result.details.status, "error");
		assert.equal(result.isError, true);
		assert.equal(result.content[0].text, "failure");
	}
	assert.equal((await run(scripted({ killed: true }))).details.status, "timeout");
	assert.match((await run(scripted({ code: "ERR_CHILD_PROCESS_STDIO_MAXBUFFER", killed: true }))).content[0].text, /output limit/);
	assert.equal((await run(scripted({ name: "AbortError" }))).details.status, "cancelled");
	assert.equal((await run(load(() => { throw new Error("synchronous spawn failure"); }))).details.status, "error");
	for (const closeFirst of [false, true]) {
		const aborter = new AbortController();
		const child = new EventEmitter();
		let callback;
		child.kill = signal => { assert.equal(signal, "SIGKILL"); callback({ name: "AbortError" }, "", ""); return true; };
		const tool = load((_bin, _args, _options, cb) => { callback = cb; return child; });
		let settled = false;
		const wait = run(tool, undefined, aborter.signal).then(value => { settled = true; return value; });
		if (closeFirst) child.emit("close");
		aborter.abort();
		if (closeFirst) callback({ name: "AbortError" }, "", "");
		await new Promise(resolve => setImmediate(resolve));
		if (!closeFirst) assert.equal(settled, false, "callback alone must not settle before close");
		if (!closeFirst) child.emit("close");
		assert.equal((await wait).details.status, "cancelled");
	}
	{
		const aborter = new AbortController();
		const child = new EventEmitter();
		let callback;
		child.kill = () => { callback({ killed: true }, "", ""); queueMicrotask(() => child.emit("close")); return true; };
		const tool = load((_bin, _args, _options, cb) => { callback = cb; aborter.abort(); return child; });
		assert.equal((await run(tool, undefined, aborter.signal)).details.status, "cancelled");
	}
	fs.writeFileSync(binary, "#!/bin/sh\nexec /bin/sleep 10\n", { mode: 0o700 });
	const controller = new AbortController();
	const pending = run(actual, undefined, controller.signal);
	setTimeout(() => controller.abort(), 30);
	const cancelled = await pending;
	assert.equal(childClosed, true, "real cancelled child closed before execute resolved");
	assert.equal(cancelled.details.status, "cancelled");
	assert.equal(cancelled.isError, true);
	fs.unlinkSync(binary);
	if (candidate) {
		assert(path.isAbsolute(candidate));
		assert.equal(createHash("sha256").update(fs.readFileSync(candidate)).digest("hex"), "b8f65779b8b1eeb8e91e4d4b444de4f07cc396274fcf1a2235540b54484685f1");
		fs.symlinkSync(candidate, binary);
		fs.writeFileSync(path.join(cwd, "-odd file.ksh"), "#!/bin/ksh\nprintf '%s\\n' ok\n");
		for (const file of ["-odd file.ksh", path.join(cwd, "-odd file.ksh")]) {
			const result = await run(actual, file);
			assert.equal(result.details.status, "clean", JSON.stringify(result));
		}
		fs.writeFileSync(path.join(cwd, "bad.ksh"), "#!/bin/ksh\ntypeset -A values\n");
		const bad = await run(actual, "bad.ksh");
		assert.equal(bad.details.status, "diagnostics", JSON.stringify(bad));
		assert.match(bad.content[0].text, /SL2101/);
		assert.equal(bad.isError, false);
		const unreadable = await run(actual, "absent.ksh");
		assert.equal(unreadable.details.status, "error");
		assert.equal(unreadable.details.exitCode, 2);
		console.log("PASS exact shell candidate invoked through registered extension in synthetic HOME");
	} else {
		console.log("SKIP exact candidate checks: pass an explicit candidate as third argument");
	}
	{
		const manifest = JSON.parse(fs.readFileSync(path.join(root, ".pi/agent/resources.json")));
		for (const relative of ["extensions/shell-tools.ts", ".gitignore"]) {
			const entries = manifest.files.filter(entry => entry.path === relative);
			assert.equal(entries.length, 1);
			const file = path.join(root, ".pi/agent", relative);
			assert.equal(entries[0].sha256, createHash("sha256").update(fs.readFileSync(file)).digest("hex"));
			assert.equal(entries[0].mode, "0644");
			assert.equal(fs.statSync(file).mode & 0o777, 0o644);
		}
		for (const list of [manifest.extensions, manifest.crew.extensions]) {
			assert.equal(list.filter(value => value === "extensions/shell-tools.ts").length, 1);
		}
		assert(!manifest.crew.excludeExtensions.includes("extensions/shell-tools.ts"));
		const { routes } = await import(pathToFileURL(path.join(root, ".local/share/openbsd/pi/portable/routes.mjs")));
		const selected = manifest.files.filter(entry => !manifest.sourceOnly.includes(entry.path));
		const { route } = routes("/fixture/revision", "/fixture/home", manifest, selected);
		for (const profile of [route.generic, route.campaign]) {
			assert(profile.extensions.includes("/fixture/revision/agent/extensions/shell-tools.ts"));
		}
		assert.throws(() => routes("/fixture/revision", "/fixture/home", manifest, selected.filter(entry => entry.path !== "extensions/shell-tools.ts")), /unlisted route resource/);
		assert(fs.readFileSync(path.join(root, ".pi/agent/.gitignore"), "utf8").split("\n").includes("!extensions/shell-tools.ts"));
		const child = fs.readFileSync(path.join(root, ".pi/agent/extensions/subagent/child-policy.ts"), "utf8");
		assert(!child.includes("shell_check") && !child.includes("shell-tools"));
	}
	console.log("PASS actual registered shell_check: bounded argv, errors, diagnostics, real abort and resource/root admission; VM SDK stand-in, not native Pi loader");
} finally {
	fs.rmSync(home, { recursive: true, force: true });
}
