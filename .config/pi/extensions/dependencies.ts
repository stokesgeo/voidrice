// Dependencies: ask before adding one, by how risky its source is.
//   npm, npx, pnpm, yarn, bun installs     high: always ask (install scripts,
//                                           deep trees); refused without a UI
//   pip install, uv add/pip install,        medium: ask; allowed without a UI
//   go get/install, cargo add/install
//   pkg_add, and installing from a lock     allowed (OpenBSD packages; uv sync,
//   (uv sync, go mod download, cargo build)  go mod download, cargo build)
//   editing an npm dependency list          ask (package.json, Pi's packages,
//                                           the approved npm list)
// The command is matched as text: that catches an accident, not a command
// built to get around it.
import path from 'node:path';
import type { ExtensionAPI } from '@earendil-works/pi-coding-agent';

const NPM = /(^|[\s;&|(`])(npm\s+(install|i|add|ci)\b|npx\s|pnpm\s+(add|install|i|dlx)\b|yarn\s+(add|install|dlx)\b|bun\s+(add|install|i|x)\b|bunx\s)/;
const ADD = /(^|[\s;&|(`/])((pip3?|python3?\s+-m\s+pip)\s+install\b|uv\s+(add|pip\s+install|tool\s+install)\b|go\s+(get|install)\b|cargo\s+(add|install)\b)/;
const NPM_LISTS = new Set(['package.json', 'package-lock.json', 'npm-shrinkwrap.json']);
const NPM_LIST_PATHS = ['.local/share/openbsd/pi/packages', '.local/share/openbsd/npm-approved'];

// The decision for one call: 'allow', 'npm' (high), 'add' (medium), 'npm-list'.
export function judge(tool: string, input: any): string {
	if (tool === 'bash' && typeof input?.command === 'string') {
		const command = input.command;
		if (NPM.test(command)) return 'npm';
		if (ADD.test(command)) return 'add';
		return 'allow';
	}
	if ((tool === 'edit' || tool === 'write') && typeof input?.path === 'string') {
		const file = input.path;
		if (NPM_LISTS.has(path.basename(file)) || NPM_LIST_PATHS.some(p => file === p || file.endsWith('/' + p)))
			return 'npm-list';
	}
	return 'allow';
}

const WARN: Record<string, string> = {
	npm: 'npm is high risk: packages run install scripts and pull deep dependency trees. Allow this install?',
	add: 'This adds a dependency from PyPI, Go or crates.io (medium risk). Prefer an OpenBSD package; otherwise pin and lock it. Allow it?',
	'npm-list': 'This adds or changes an npm dependency, which is high risk. Allow the edit?',
};

export default function (pi: ExtensionAPI) {
	pi.on('tool_call', async (event: any, ctx: any) => {
		const kind = judge(event.toolName, event.input);
		if (kind === 'allow') return;
		if (!ctx.hasUI) {
			if (kind === 'add') return;
			return { block: true, reason: 'npm dependencies are high risk; ask the owner to approve this one.' };
		}
		const what = event.toolName === 'bash' ? event.input.command : event.input.path;
		const ok = await ctx.ui.confirm(`Dependency: ${what}`, WARN[kind]);
		if (!ok) return { block: true, reason: `The user declined: ${what}` };
	});
}
