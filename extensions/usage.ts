/**
 * Raw /usage — track tokens and cost for this session.
 *
 * My own minimal tracker. It accumulates the per-message usage pi reports on
 * `message_end` and prints session totals with `/usage`. Provider-agnostic: no
 * provider-specific quota logic. A footer widget and persistent daily history
 * come later.
 */

import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

interface Usage {
	input?: number;
	output?: number;
	cacheRead?: number;
	cacheWrite?: number;
	cost?: { total?: number };
}

interface Totals {
	messages: number;
	input: number;
	output: number;
	cacheRead: number;
	cacheWrite: number;
	cost: number;
}

export default function (pi: ExtensionAPI) {
	const total: Totals = { messages: 0, input: 0, output: 0, cacheRead: 0, cacheWrite: 0, cost: 0 };

	pi.on("message_end", async (event) => {
		const msg = (event as { message?: { role?: string; usage?: Usage } }).message;
		if (!msg || msg.role !== "assistant" || !msg.usage) return;
		const u = msg.usage;
		total.messages += 1;
		total.input += u.input ?? 0;
		total.output += u.output ?? 0;
		total.cacheRead += u.cacheRead ?? 0;
		total.cacheWrite += u.cacheWrite ?? 0;
		total.cost += u.cost?.total ?? 0;
	});

	pi.registerCommand("usage", {
		description: "Show token and cost totals for this session",
		handler: async (_args, ctx) => {
			const n = (x: number) => x.toLocaleString("en-US");
			ctx.ui.notify(
				[
					`Assistant messages: ${total.messages}`,
					`Input: ${n(total.input)}   Output: ${n(total.output)}`,
					`Cache read: ${n(total.cacheRead)}   Cache write: ${n(total.cacheWrite)}`,
					`Estimated cost: $${total.cost.toFixed(4)}`,
				].join("\n"),
				"info",
			);
		},
	});
}