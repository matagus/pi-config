/**
 * /usage — tokens and cost, with a footer widget and daily history.
 *
 * Grown from the raw session tracker. It accumulates the per-message usage pi
 * reports on `message_end`, keeps per-model daily totals in a local JSON file
 * (gitignored, never committed), and shows a running total in the footer via
 * `ctx.ui.setStatus`.
 *
 * Provider-agnostic. I checked whether the Qwen Cloud Token Plan exposes a
 * quota/usage endpoint; usage is console-only, so this accumulates locally from
 * pi's usage events instead of showing a live plan budget.
 *
 * Inspired by tomiroth's opencode-go-usage.ts (credited in docs/inspirations.md).
 */

import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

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

// date (YYYY-MM-DD) -> model key -> totals
type History = Record<string, Record<string, Totals>>;

const HISTORY_FILE = join(dirname(fileURLToPath(import.meta.url)), "usage-history.json");
const STATUS_KEY = "usage";

const empty = (): Totals => ({ messages: 0, input: 0, output: 0, cacheRead: 0, cacheWrite: 0, cost: 0 });
const today = () => new Date().toISOString().slice(0, 10);
const n = (x: number) => x.toLocaleString("en-US");
const money = (x: number) => `$${x.toFixed(4)}`;

function load(): History {
	try {
		if (existsSync(HISTORY_FILE)) return JSON.parse(readFileSync(HISTORY_FILE, "utf8")) as History;
	} catch {
		// corrupt history should not break the session
	}
	return {};
}

function save(h: History) {
	try {
		writeFileSync(HISTORY_FILE, JSON.stringify(h, null, 2));
	} catch {
		// best effort; the footer still works from memory
	}
}

function add(t: Totals, u: Usage) {
	t.messages += 1;
	t.input += u.input ?? 0;
	t.output += u.output ?? 0;
	t.cacheRead += u.cacheRead ?? 0;
	t.cacheWrite += u.cacheWrite ?? 0;
	t.cost += u.cost?.total ?? 0;
}

export default function (pi: ExtensionAPI) {
	const history = load();
	const session = empty();

	const dayTotals = (): Totals => {
		const day = history[today()] ?? {};
		const t = empty();
		for (const m of Object.values(day)) {
			t.messages += m.messages;
			t.input += m.input;
			t.output += m.output;
			t.cacheRead += m.cacheRead;
			t.cacheWrite += m.cacheWrite;
			t.cost += m.cost;
		}
		return t;
	};

	const statusText = () => `usage: today ${money(dayTotals().cost)} · session ${money(session.cost)}`;
	const refresh = (ctx: { ui: { setStatus: (k: string, v: string) => void } }) =>
		ctx.ui.setStatus(STATUS_KEY, statusText());

	pi.on("session_start", async (_event, ctx) => refresh(ctx));

	pi.on("message_end", async (event, ctx) => {
		const msg = (event as { message?: { role?: string; usage?: Usage } }).message;
		if (!msg || msg.role !== "assistant" || !msg.usage) return;
		const model = ctx.model ? `${ctx.model.provider}/${ctx.model.id}` : "unknown";
		add(session, msg.usage);
		const day = (history[today()] ??= {});
		add((day[model] ??= empty()), msg.usage);
		save(history);
		refresh(ctx);
	});

	pi.registerCommand("usage", {
		description: "Show session, today and per-model token/cost totals",
		handler: async (_args, ctx) => {
			const lines = [
				`Session: ${session.messages} msgs · in ${n(session.input)} · out ${n(session.output)} · ${money(session.cost)}`,
				`Today:   ${money(dayTotals().cost)} (cache read ${n(dayTotals().cacheRead)}, write ${n(dayTotals().cacheWrite)})`,
			];
			const day = history[today()] ?? {};
			for (const [model, t] of Object.entries(day)) {
				lines.push(`  ${model}: ${t.messages} msgs · ${money(t.cost)}`);
			}
			lines.push(`History: ${HISTORY_FILE}`);
			ctx.ui.notify(lines.join("\n"), "info");
		},
	});
}