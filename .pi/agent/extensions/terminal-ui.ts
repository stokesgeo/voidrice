// The working indicator redraws the screen every 80 ms by default; every
// 250 ms keeps xterm and the CPU quieter while a model works.
import type { ExtensionAPI } from '@earendil-works/pi-coding-agent';

export default function (pi: ExtensionAPI) {
	pi.on('session_start', (_event, ctx) => {
		if (ctx.mode === 'tui') ctx.ui.setWorkingIndicator({ intervalMs: 250 });
	});
}
