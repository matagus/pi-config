/**
 * Raw /config — a single toggle for the thinking level.
 *
 * Minimal first version: `/config` cycles the level, `/config <level>` sets it,
 * `/config status` shows it. The tabbed settings modal (Length / Narration /
 * Thinking / Model) comes much later.
 */

import type { ExtensionAPI, ThinkingLevel } from "@earendil-works/pi-coding-agent";

const LEVELS: ThinkingLevel[] = ["off", "minimal", "low", "medium", "high"];

export default function (pi: ExtensionAPI) {
	let current: ThinkingLevel = "off";

	pi.registerCommand("config", {
		description: "Toggle the thinking level (off/minimal/low/medium/high)",
		handler: async (args, ctx) => {
			const arg = args.trim().toLowerCase();

			if (arg === "status") {
				ctx.ui.notify(`Thinking level: ${current}`, "info");
				return;
			}

			if (arg) {
				if (!LEVELS.includes(arg as ThinkingLevel)) {
					ctx.ui.notify(`Unknown level "${arg}". Use: ${LEVELS.join(", ")}`, "warning");
					return;
				}
				current = arg as ThinkingLevel;
			} else {
				current = LEVELS[(LEVELS.indexOf(current) + 1) % LEVELS.length];
			}

			pi.setThinkingLevel(current);
			ctx.ui.notify(`Thinking level: ${current}`, "info");
		},
	});
}