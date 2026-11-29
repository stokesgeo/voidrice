import assert from "node:assert/strict";
import * as fs from "node:fs";
import * as path from "node:path";
import { tmpdir } from "node:os";
import { createHash } from "node:crypto";
import { spawnSync } from "node:child_process";
import { fileURLToPath, pathToFileURL } from "node:url";
import { admittedProject } from "../../openbsd/pi/portable/admission.mjs";

const script = fileURLToPath(import.meta.url);
const root = path.resolve(path.dirname(script), "../../../..");
const portable = path.join(root, ".local/share/openbsd/pi/portable");
const [project, candidate, worker] = process.argv.slice(2);
assert(process.argv.length === 4 || (process.argv.length === 5 && worker === "--worker"),
	"usage: node pi-shell-native.mjs /absolute/admitted/project /absolute/exact/shell-candidate");
for (const value of [project, candidate]) assert(path.isAbsolute(value), "absolute input paths required");
const candidateHash = "b8f65779b8b1eeb8e91e4d4b444de4f07cc396274fcf1a2235540b54484685f1";
assert.equal(createHash("sha256").update(fs.readFileSync(candidate)).digest("hex"), candidateHash, "exact reviewed shell candidate required");

if (!worker) {
	const home = fs.mkdtempSync(path.join(tmpdir(), "pi-shell-native-"));
	fs.chmodSync(home, 0o700);
	try {
		for (const directory of ["tmp", ".cache", ".config", ".local/share", ".pi/agent"])
			fs.mkdirSync(path.join(home, directory), { recursive: true, mode: 0o700 });
		const child = spawnSync(process.execPath, [script, project, candidate, "--worker"], {
			cwd: home,
			env: {
				HOME: home,
				TMPDIR: path.join(home, "tmp"),
				XDG_CACHE_HOME: path.join(home, ".cache"),
				XDG_CONFIG_HOME: path.join(home, ".config"),
				XDG_DATA_HOME: path.join(home, ".local/share"),
				PI_CODING_AGENT_DIR: path.join(home, ".pi/agent"),
				PATH: "/bin:/usr/bin:/usr/local/bin",
				LANG: "C",
				JITI_FS_CACHE: "0",
				JITI_MODULE_CACHE: "0",
			},
			stdio: "inherit",
			timeout: 180000,
			killSignal: "SIGKILL",
		});
		assert.ifError(child.error);
		assert.equal(child.signal, null, "native loader subprocess terminated by signal");
		assert.equal(child.status, 0, "native loader subprocess failed");
	} finally {
		fs.rmSync(home, { recursive: true, force: true });
	}
} else {
	const home = process.env.HOME;
	assert(home && path.isAbsolute(home));
	assert.equal(process.cwd(), home);
	assert.equal(process.env.PI_CODING_AGENT_DIR, path.join(home, ".pi/agent"));
	for (const key of ["NODE_OPTIONS", "NODE_PATH", "PI_PACKAGE_DIR", "ESBUILD_BINARY_PATH"])
		assert.equal(process.env[key], undefined, "inherited injection: " + key);
	const lock = JSON.parse(fs.readFileSync(path.join(portable, "dependencies.json"), "utf8"));
	const admission = admittedProject(project, lock.acquisition.pristine, portable);
	assert.deepEqual(Object.keys(admission.provenance.gates).sort(), ["graph", "scan", "signatures"]);
	console.log("PASS pristine receipt, source-owned locks, graph, signatures, scan and exact installed inventory admitted before runtime import");
	const sourcePath = path.join(root, ".pi/agent/extensions/shell-tools.ts");
	const cwd = path.join(home, "scripts with spaces");
	fs.mkdirSync(cwd, { mode: 0o700 });
	const binary = path.join(home, ".local/bin/shell-lsp-oksh");
	fs.mkdirSync(path.dirname(binary), { recursive: true, mode: 0o700 });
	fs.symlinkSync(candidate, binary);
	const { loadExtensions } = await import(pathToFileURL(path.join(project,
		"node_modules/@earendil-works/pi-coding-agent/dist/core/extensions/loader.js")));
	const loaded = await loadExtensions([sourcePath], cwd);
	assert.deepEqual(loaded.errors, []);
	assert.deepEqual(loaded.warnings, []);
	assert.equal(loaded.extensions.length, 1);
	const extension = loaded.extensions[0];
	assert.equal(extension.resolvedPath, sourcePath);
	assert(extension.tools instanceof Map);
	assert.deepEqual([...extension.tools.keys()], ["shell_check"]);
	const tool = extension.tools.get("shell_check").definition;
	assert.equal(tool.name, "shell_check");
	assert.equal(tool.executionMode, "sequential");
	assert.equal(tool.parameters.type, "object");
	assert.equal(tool.parameters.properties.path.type, "string");
	assert.equal(tool.parameters.properties.path.minLength, 1);
	assert.deepEqual(tool.parameters.required, ["path"]);
	for (const key of ["pendingProviderRegistrations", "pendingNativeProviderRegistrations", "pendingVirtualModelRegistrations"])
		assert.deepEqual(loaded.runtime[key], []);
	const run = file => tool.execute("native-shell-fixture", { path: file }, undefined, { cwd });
	const cleanFile = path.join(cwd, "-odd file.ksh");
	fs.writeFileSync(cleanFile, "#!/bin/ksh\nprintf '%s\\n' ok\n", { mode: 0o600 });
	for (const file of [path.basename(cleanFile), cleanFile]) {
		const result = await run(file);
		assert.equal(result.details.status, "clean", JSON.stringify(result));
		assert.equal(result.details.exitCode, 0);
		assert.equal(result.isError, false);
	}
	fs.writeFileSync(path.join(cwd, "bad file.ksh"), "#!/bin/ksh\ntypeset -A values\n", { mode: 0o600 });
	const bad = await run("bad file.ksh");
	assert.equal(bad.details.status, "diagnostics", JSON.stringify(bad));
	assert.equal(bad.details.exitCode, 1);
	assert.equal(bad.isError, false);
	assert.match(bad.content[0].text, /SL2101/);
	const missing = await run("-absent file.ksh");
	assert.equal(missing.details.status, "error", JSON.stringify(missing));
	assert.equal(missing.details.exitCode, 2);
	assert.equal(missing.isError, true);
	assert.equal(createHash("sha256").update(fs.readFileSync(candidate)).digest("hex"), candidateHash);
	console.log("PASS native Pi loadExtensions/Jiti loaded source shell-tools.ts with real TypeBox; actual registered shell_check executed exact candidate for relative/absolute clean paths, SL2101 and filename error in isolated synthetic HOME; no provider/auth/session calls");
}
