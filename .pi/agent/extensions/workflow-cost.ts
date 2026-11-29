// Workflow cost: Pi's footer counts only this session's own model calls.
// Subagents run as separate pi processes, and the subagent tool returns their
// usage; add it, so the status line shows what the whole workflow cost.
import type { ExtensionAPI } from '@earendil-works/pi-coding-agent';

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

export default function (pi: ExtensionAPI) {
	const update = (_event: unknown, ctx: any) => {
		const { own, subagents } = workflowCost(ctx.sessionManager.getBranch());
		ctx.ui.setStatus('workflow-cost', subagents > 0
			? `workflow $${(own + subagents).toFixed(3)} (subagents $${subagents.toFixed(3)})` : undefined);
	};
	pi.on('session_start', update);
	pi.on('turn_end', update);
}
