import { execFile } from "node:child_process";
import * as path from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { Type } from "typebox";

export default function (pi: ExtensionAPI) {
	pi.registerTool({
		name: "shell_check",
		label: "Check shell script",
		description: "Run installed shell-lsp-oksh diagnostics on one shell file without modifying it. Reports SL and SC findings. Use after writing or editing shell scripts.",
		parameters: Type.Object({
			path: Type.String({ minLength: 1, description: "Shell file path, relative to the session directory or absolute" }),
		}),
		executionMode: "sequential",
		async execute(_id, params, signal, _update, ctx) {
			const result = (status: string, text: string, exitCode: number | null = null) => ({
				content: [{ type: "text" as const, text }],
				details: { status, exitCode },
				isError: status !== "clean" && status !== "diagnostics",
			});
			if (signal?.aborted) return result("cancelled", "shell_check cancelled.");
			if (!process.env.HOME || !path.isAbsolute(process.env.HOME)) {
				return result("error", "shell_check requires an absolute HOME to locate the installed shell-lsp-oksh.");
			}
			const binary = path.join(process.env.HOME, ".local/bin/shell-lsp-oksh");
			const file = path.resolve(ctx.cwd, params.path);
			return new Promise<ReturnType<typeof result>>((resolve) => {
				let closed = false;
				let outcome: ReturnType<typeof result> | undefined;
				const finish = (value: ReturnType<typeof result>) => {
					outcome = value;
					if (closed) resolve(value);
				};
				try {
					const child = execFile(binary, ["check", "-f", "gcc", file], {
						cwd: ctx.cwd, timeout: 30000, killSignal: "SIGKILL", maxBuffer: 1024 * 1024,
					}, (error, stdout, stderr) => {
						const output = [stdout, stderr].filter(Boolean).join("").trim();
						if (signal?.aborted || error?.name === "AbortError") {
							finish(result("cancelled", "shell_check cancelled."));
						} else if (error?.code === "ENOENT") {
							finish(result("error", `shell_check could not find ${binary}. Build and review a candidate, then request explicit installation; this tool does not build or install it.`));
						} else if (error?.code === "ERR_CHILD_PROCESS_STDIO_MAXBUFFER") {
							finish(result("error", "shell_check exceeded the 1 MiB output limit."));
						} else if (error?.killed) {
							finish(result("timeout", "shell_check exceeded its 30 second execution limit."));
						} else if (error && error.code !== 1) {
							finish(result("error", output || `shell_check could not run shell-lsp-oksh: ${error.message}`, typeof error.code === "number" ? error.code : null));
						} else {
							finish(result(error ? "diagnostics" : "clean", output || (error ? "shell-lsp-oksh reported findings." : "clean"), error ? 1 : 0));
						}
					});
					const abort = () => { child.kill("SIGKILL"); };
					child.once("close", () => {
						closed = true;
						signal?.removeEventListener("abort", abort);
						if (outcome) resolve(outcome);
					});
					signal?.addEventListener("abort", abort, { once: true });
					if (signal?.aborted) abort();
				} catch (error) {
					resolve(result("error", `shell_check could not start shell-lsp-oksh: ${error instanceof Error ? error.message : String(error)}`));
				}
			});
		},
	});
}
