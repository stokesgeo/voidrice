// Guards: every tool call goes past the agent guard
// (~/.local/share/openbsd/guard), the rules Crush, OpenCode and Hermes check
// too, and Pi asks you about what it flags:
//   private (~/.agents/private)      every time, with a warning
//   outside the project              once, for this directory this session, or no
//   npm installs, npm list edits     high risk
//   pip/uv/go/cargo installs         medium risk
// Without a UI (print, json) private paths and the high-risk ones are refused
// and the rest allowed. When the guard cannot run, every call is refused with
// the reason. A guard against mistakes, not a sandbox: commands are matched
// as text.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import type { ExtensionAPI } from '@earendil-works/pi-coding-agent';

export type Verdict = { verdict: string; target?: string; reason?: string; question?: string };

// The guard's verdict on one call; rejects when it cannot run.
export function check(tool: string, input: unknown, cwd: string): Promise<Verdict> {
	const guard = path.join(os.homedir(), '.local/share/openbsd/guard/guard.py');
	return new Promise((resolve, reject) => {
		const child = spawn('python3', [guard], { stdio: ['pipe', 'pipe', 'pipe'] });
		let out = '', err = '';
		child.stdout.on('data', d => { out += d; });
		child.stderr.on('data', d => { err += d; });
		child.on('error', reject);
		child.on('close', code => {
			try {
				if (code !== 0) throw new Error(err.trim() || `exit ${code}`);
				resolve(JSON.parse(out));
			} catch (e) { reject(e); }
		});
		child.stdin.end(JSON.stringify({ tool, input, cwd }));
	});
}

const inside = (dir: string, file: string) => file === dir || file.startsWith(dir.replace(/\/$/, '') + '/');

export default function (pi: ExtensionAPI) {
	const allowedDirs = new Set<string>();
	pi.on('session_start', () => allowedDirs.clear());
	pi.on('tool_call', async (event: any, ctx: any) => {
		let v: Verdict;
		try {
			v = await check(event.toolName, event.input, ctx.sessionManager.getCwd());
		} catch (e: any) {
			return { block: true, reason: `The agent guard could not run (${e?.message ?? e}); ask the user to fix it.` };
		}
		if (v.verdict === 'allow') return;
		const file = v.target!;
		if (v.verdict === 'outside') {
			if (!ctx.hasUI || [...allowedDirs].some(d => inside(d, file))) return;
			const dir = fs.existsSync(file) && fs.statSync(file).isDirectory() ? file : path.dirname(file);
			const choice = await ctx.ui.select(v.question, ['Allow once', `Allow ${dir} for this session`, 'No']);
			if (choice === 'Allow once') return;
			if (choice?.startsWith('Allow ')) { allowedDirs.add(dir); return; }
			return { block: true, reason: `The user declined ${event.toolName} on ${file}.` };
		}
		if (!ctx.hasUI)
			return v.verdict === 'add' ? undefined : { block: true, reason: v.reason };
		const title = v.verdict === 'private' ? `Private: ${file}` : `Dependency: ${file}`;
		if (!await ctx.ui.confirm(title, v.question))
			return { block: true, reason: `The user declined ${event.toolName} on ${file}.` };
	});
}
