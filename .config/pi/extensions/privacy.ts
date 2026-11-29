// Privacy: ask before a file tool reaches outside the project, and always
// before it touches a private path (~/.agents/private, shared with Crush).
//   inside the project       allowed
//   outside the project      ask: once, for this directory this session, or no
//   on the private list      ask every time, with a warning
// Without a UI (print, json) outside paths are allowed and private ones refused.
// bash is checked only for private paths written in the command: that catches
// an accident, not a command built to get around it.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import type { ExtensionAPI } from '@earendil-works/pi-coding-agent';

const FILE_TOOLS = new Set(['read', 'edit', 'write', 'grep', 'find', 'ls']);

export function privateList(home: string, text: string): string[] {
	return text.split('\n').map(line => line.trim()).filter(line => line && !line.startsWith('#'))
		.map(line => line === '~' ? home : line.startsWith('~/') ? path.join(home, line.slice(2)) : line);
}

export function isPrivate(file: string, list: string[]): boolean {
	return list.some(entry => /[*?[]/.test(entry)
		? path.matchesGlob(file, entry) || path.matchesGlob(file, entry + '/**')
		: file === entry || file.startsWith(entry.replace(/\/$/, '') + '/'));
}

export function resolve(cwd: string, home: string, p: string | undefined): string {
	if (!p) return cwd;
	if (p === '~') return home;
	if (p.startsWith('~/')) return path.join(home, p.slice(2));
	return path.resolve(cwd, p);
}

const inside = (dir: string, file: string) => file === dir || file.startsWith(dir.replace(/\/$/, '') + '/');

// The decision for one call: 'allow', 'ask' (outside the project), 'private'.
export function judge(cwd: string, home: string, list: string[], tool: string, input: any): { kind: string; file?: string } {
	if (FILE_TOOLS.has(tool)) {
		const file = resolve(cwd, home, input?.path);
		if (isPrivate(file, list)) return { kind: 'private', file };
		return inside(cwd, file) ? { kind: 'allow' } : { kind: 'ask', file };
	}
	if (tool === 'bash' && typeof input?.command === 'string') {
		const command = input.command.replaceAll('$HOME', home).replace(/(^|[\s'"=:])~(?=\/|\s|$)/g, `$1${home}`);
		const hit = list.find(entry => !/[*?[]/.test(entry) && command.includes(entry));
		if (hit) return { kind: 'private', file: hit };
	}
	return { kind: 'allow' };
}

export default function (pi: ExtensionAPI) {
	const allowedDirs = new Set<string>();
	pi.on('session_start', () => allowedDirs.clear());
	pi.on('tool_call', async (event: any, ctx: any) => {
		const home = os.homedir();
		let text = '';
		try { text = fs.readFileSync(path.join(home, '.agents/private'), 'utf8'); } catch {}
		const cwd = ctx.sessionManager.getCwd();
		const verdict = judge(cwd, home, privateList(home, text), event.toolName, event.input);
		if (verdict.kind === 'allow') return;
		const file = verdict.file!;
		if (verdict.kind === 'ask') {
			if (!ctx.hasUI) return;
			const dir = fs.existsSync(file) && fs.statSync(file).isDirectory() ? file : path.dirname(file);
			if ([...allowedDirs].some(d => inside(d, file))) return;
			const choice = await ctx.ui.select(`${event.toolName} outside the project: ${file}`,
				['Allow once', `Allow ${dir} for this session`, 'No']);
			if (choice === 'Allow once') return;
			if (choice?.startsWith('Allow ')) { allowedDirs.add(dir); return; }
			return { block: true, reason: `The user declined ${event.toolName} on ${file}.` };
		}
		if (!ctx.hasUI)
			return { block: true, reason: `${file} is private (~/.agents/private); ask the user to do this themselves.` };
		const ok = await ctx.ui.confirm(`Private: ${file}`,
			`${event.toolName} wants ${file}, which ~/.agents/private lists as private. Allow this once?`);
		if (!ok) return { block: true, reason: `The user declined ${event.toolName} on private ${file}.` };
	});
}
