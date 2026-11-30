// Changes: lines added and removed in the session's git tree since the
// request came in (edits already there are not counted), shown as a status
// ("+120 −340") after each run; and a size check before the agent's last
// word: when a change is more than a few lines or adds files, the agent gets
// its measured size back once and must cut what was not asked for. The
// measure, not the model's sense of size, starts the check.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { ExtensionAPI } from '@earendil-works/pi-coding-agent';

export function changes(shortstat: string): string | undefined {
	const added = Number(/(\d+) insertion/.exec(shortstat)?.[1] ?? 0);
	const removed = Number(/(\d+) deletion/.exec(shortstat)?.[1] ?? 0);
	return added || removed ? `+${added} −${removed}` : undefined;
}

export function sizeCheck(added: number, removed: number, files: number, created: string[]): string | undefined {
	if (added + removed <= 10 && !created.length) return undefined;
	return `Size check, before you reply. Your change since the request: +${added} −${removed} lines in ${files} files` +
		(created.length ? `, ${created.length} new (${created.slice(0, 8).join(', ')})` : '') + '.\n' +
		'Hold it against the request, not against what would be good to have. Cut what was not asked for: ' +
		'new files, options, fallbacks, logs, wrappers, helpers used once, tests or docs beyond the one the change needs. ' +
		'Fold repeats. Prefer changing an existing line to adding new ones. ' +
		'Make the cuts now, yourself; do not ask about them. Then finish. If it is already the smallest change that does what was asked, say so in one line and finish; do not add anything.';
}

export default function (pi: ExtensionAPI) {
	// base: the tree as it was when the request came in (uncommitted edits
	// included, via git stash create); before: files untracked then.
	let base = 'HEAD', before = new Set<string>(), checked = false;
	const git = (ctx: any, args: string[]) => pi.exec('git', args, { cwd: ctx.sessionManager.getCwd(), timeout: 5000 });
	const update = async (ctx: any) => {
		if (!ctx.hasUI) return;
		const r = await git(ctx, ['diff', base, '--shortstat']);
		ctx.ui.setStatus('changes', r.code === 0 ? changes(r.stdout) : undefined);
	};
	pi.on('session_start', (_event, ctx) => update(ctx));
	pi.on('agent_settled', (_event, ctx) => update(ctx));
	pi.on('before_agent_start', async (event: any, ctx) => {
		if (event.messageType !== 'user') return;
		const snap = await git(ctx, ['stash', 'create']);
		base = snap.code === 0 && snap.stdout.trim() ? snap.stdout.trim() : 'HEAD';
		const untracked = await git(ctx, ['ls-files', '-o', '--exclude-standard']);
		before = new Set(untracked.code === 0 ? untracked.stdout.split('\n').filter(Boolean) : []);
		checked = false;
	});
	pi.on('agent_before_settle', async (event: any, ctx) => {
		if (checked) return;
		checked = true;
		const stat = await git(ctx, ['diff', base, '--numstat']);
		const untracked = await git(ctx, ['ls-files', '-o', '--exclude-standard']);
		if (stat.code !== 0 || untracked.code !== 0) return;
		let added = 0, removed = 0, files = 0;
		for (const line of stat.stdout.split('\n').filter(Boolean)) {
			const [a, r] = line.split('\t');
			added += Number(a) || 0; removed += Number(r) || 0; files++;
		}
		const created = untracked.stdout.split('\n').filter((f) => f && !before.has(f));
		for (const f of created) {
			try { added += readFileSync(join(ctx.sessionManager.getCwd(), f), 'utf8').split('\n').length; } catch { /* unreadable: count the file only */ }
		}
		const text = sizeCheck(added, removed, files + created.length, created);
		if (!text) return;
		return { entries: [...event.entries, { type: 'custom_message', customType: 'size-check', content: text, display: false }], continue: true };
	});
}
