// Changes: lines added and removed in the session's git tree against HEAD,
// shown as a status ("+120 −340") after each run. A first measure of whether
// work is making things simpler. One git call per run; nothing outside a git
// tree or with no changes. Untracked files are not counted.
import type { ExtensionAPI } from '@earendil-works/pi-coding-agent';

export function changes(shortstat: string): string | undefined {
	const added = Number(/(\d+) insertion/.exec(shortstat)?.[1] ?? 0);
	const removed = Number(/(\d+) deletion/.exec(shortstat)?.[1] ?? 0);
	return added || removed ? `+${added} −${removed}` : undefined;
}

export default function (pi: ExtensionAPI) {
	const update = async (ctx: any) => {
		if (!ctx.hasUI) return;
		const r = await pi.exec('git', ['diff', 'HEAD', '--shortstat'], { cwd: ctx.sessionManager.getCwd(), timeout: 3000 });
		ctx.ui.setStatus('changes', r.code === 0 ? changes(r.stdout) : undefined);
	};
	pi.on('session_start', (_event, ctx) => update(ctx));
	pi.on('agent_settled', (_event, ctx) => update(ctx));
}
