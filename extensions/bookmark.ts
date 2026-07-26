/**
 * Raw /bookmark — mark the last assistant message so I can find it in /tree.
 *
 * Based on pi's examples/extensions/bookmark.ts. This is the minimal first
 * version: one command and an automatic label. Custom labels, unbookmark and
 * nicer tree navigation come later.
 */

import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

export default function (pi: ExtensionAPI) {
	pi.registerCommand("bookmark", {
		description: "Bookmark the last assistant message",
		handler: async (_args, ctx) => {
			const entries = ctx.sessionManager.getEntries();
			for (let i = entries.length - 1; i >= 0; i--) {
				const entry = entries[i];
				if (entry.type === "message" && entry.message.role === "assistant") {
					const label = `bookmark-${new Date().toISOString().slice(0, 16)}`;
					pi.setLabel(entry.id, label);
					ctx.ui.notify(`Bookmarked: ${label}`, "info");
					return;
				}
			}
			ctx.ui.notify("No assistant message to bookmark", "warning");
		},
	});
}