// Footer: what this session is using, at a glance.
//   model · thinking · context used of the window · cost of the whole workflow
//   folder (branch) · session name
//   other extensions' statuses (wrapped, never cut off)
// Cost includes subagents: they run as separate pi processes and the subagent
// tool returns their usage, which Pi's own footer leaves out. /footer switches
// to Pi's footer and back.
import type { ExtensionAPI } from '@earendil-works/pi-coding-agent';
import { wrapTextWithAnsi } from '@earendil-works/pi-tui';

export function workflowCost(entries: any[]): { own: number; subagents: number } {
	let own = 0, subagents = 0;
	for (const entry of entries) {
		if (entry?.type !== 'message') continue;
		const message = entry.message;
		if (message?.role === 'assistant') own += message.usage?.cost?.total ?? 0;
		else if (message?.role === 'toolResult' && message.toolName === 'subagent')
			for (const result of message.details?.results ?? []) subagents += result.usage?.cost ?? 0;
	}
	return { own, subagents };
}

const tokens = (n: number) => n < 1000 ? `${n}` : n < 1e6 ? `${Math.round(n / 1000)}k` : `${(n / 1e6).toFixed(1)}M`;

export function footerLines(ctx: any, theme: any, data: any, width: number): string[] {
	const model = ctx.model;
	const parts = [model ? `${model.provider}/${model.id}` : 'no model'];
	if (model?.reasoning) parts.push(`thinking ${ctx.thinkingLevel ?? 'off'}`);
	const usage = ctx.getContextUsage?.();
	if (usage?.tokens != null && usage.contextWindow) {
		const text = `context ${tokens(usage.tokens)}/${tokens(usage.contextWindow)}`;
		const percent = usage.percent ?? 100 * usage.tokens / usage.contextWindow;
		parts.push(percent > 90 ? theme.fg('error', text) : percent > 70 ? theme.fg('warning', text) : text);
	}
	const { own, subagents } = workflowCost(ctx.sessionManager.getBranch());
	if (own + subagents > 0)
		parts.push(subagents > 0 ? `$${(own + subagents).toFixed(2)} (subagents $${subagents.toFixed(2)})` : `$${own.toFixed(2)}`);
	const home = process.env.HOME ?? '';
	let where = ctx.sessionManager.getCwd();
	if (home && (where === home || where.startsWith(home + '/'))) where = '~' + where.slice(home.length);
	const branch = data.getGitBranch();
	if (branch) where += ` (${branch})`;
	const name = ctx.sessionManager.getSessionName?.();
	if (name) where += ` · ${name}`;
	const lines = [...wrapTextWithAnsi(parts.join(' · '), width), ...wrapTextWithAnsi(theme.fg('dim', where), width)];
	const statuses = [...data.getExtensionStatuses().entries()].sort(([a], [b]) => a.localeCompare(b)).map(([, text]) => text);
	if (statuses.length) lines.push(...wrapTextWithAnsi(statuses.join(' · '), width));
	return lines;
}

export default function (pi: ExtensionAPI) {
	let custom = true;
	const install = (ctx: any) => {
		if (!custom) return ctx.ui.setFooter(undefined);
		ctx.ui.setFooter((tui: any, theme: any, data: any) => {
			const unsubscribe = data.onBranchChange(() => tui.requestRender());
			return { dispose: unsubscribe, invalidate() {}, render: (width: number) => footerLines(ctx, theme, data, width) };
		});
	};
	pi.on('session_start', (_event, ctx) => { if (ctx.mode === 'tui') install(ctx); });
	pi.registerCommand('footer', {
		description: "Switch between Vertrice's footer and Pi's",
		handler: async (_args, ctx) => { custom = !custom; install(ctx); },
	});
}
