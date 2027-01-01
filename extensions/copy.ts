/**
 * Copy the draft, the last answer, or its code to the clipboard.
 *
 * Trigger: ctrl+alt+y. Opens a picker offering only what exists:
 *   Prompt (draft)          unsent editor text, collapsed pastes expanded
 *   Last answer (full)      latest assistant reply, complete text
 *   Last answer (prose only)  same reply with fenced code blocks stripped
 *   Code block (…)          the single fenced block, when there is one
 *   All code blocks (N)     every fenced block, joined by blank lines
 *   Choose code block…      one entry per block when several exist
 *   Blockquote (…) / All blockquotes (N) / Choose blockquote…
 *
 * Esc cancels at any level. Copying goes through pi core's clipboard helper
 * (native command first, OSC 52 for remote/headless sessions), so no custom
 * editor or terminal-input hooks are needed and other TUI extensions keep
 * working. Extraction follows CommonMark fences: ``` and ~~~, info strings,
 * structural de-indentation, and `>` lines inside fences stay code.
 *
 * Block extraction adapted from @penumbral-labs/pi-copy-code (MIT,
 * Copyright (c) 2026 Aaron Small); draft-copy behavior inspired by
 * @kevinweber/pi-copy-prompt (MIT, Copyright (c) 2026 Kevin Weber).
 */
import {
	copyToClipboard,
	type ExtensionAPI,
	type ExtensionContext,
} from "@earendil-works/pi-coding-agent";

// ---------------------------------------------------------------------------
// Block extraction (pure helpers, exported for tests)
// ---------------------------------------------------------------------------

export type Block = { index: number; lang: string; text: string };

type Fence = { char: "`" | "~"; length: number; indent: string; lang: string };

function matchFenceOpen(line: string): Fence | undefined {
	const open = line.match(/^([ \t]*)(`{3,}|~{3,})([^\r\n]*)$/);
	if (!open) return undefined;
	const info = open[3] ?? "";
	// CommonMark: a backtick fence's info string may not contain backticks.
	if (open[2][0] === "`" && info.includes("`")) return undefined;
	return {
		char: open[2][0] as "`" | "~",
		length: open[2].length,
		indent: open[1],
		lang: info.trim().split(/\s+/)[0] || "",
	};
}

function isFenceClose(line: string, fence: Fence): boolean {
	return new RegExp(`^[ \\t]*${fence.char}{${fence.length},}[ \\t]*$`).test(line);
}

/** Fenced code blocks. An unclosed fence (e.g. mid-stream) is dropped. */
export function extractCodeBlocks(markdown: string): Block[] {
	const lines = markdown.replace(/\r\n/g, "\n").split("\n");
	const blocks: Block[] = [];
	let fence: Fence | undefined;
	let buffer: string[] = [];

	for (const line of lines) {
		if (!fence) {
			fence = matchFenceOpen(line);
			buffer = [];
			continue;
		}
		if (isFenceClose(line, fence)) {
			blocks.push({ index: blocks.length + 1, lang: fence.lang, text: buffer.join("\n") });
			fence = undefined;
			buffer = [];
			continue;
		}
		if (line.trim() === "") {
			buffer.push(line);
			continue;
		}
		// De-indent by the opening fence's structural whitespace only;
		// deeper indentation belongs to the code itself.
		let remove = 0;
		while (remove < fence.indent.length && remove < line.length && /[ \t]/.test(line[remove])) {
			remove += 1;
		}
		buffer.push(line.slice(remove));
	}
	return blocks;
}

/**
 * Blockquotes: runs of consecutive `>` lines (up to three leading spaces)
 * with one marker level and its optional following space removed. A blank or
 * unquoted line ends the quote. Fenced code is skipped, so `>` inside a
 * fence is code, not a quote; nested markers stay in the text.
 */
export function extractBlockQuotes(markdown: string): Block[] {
	const lines = markdown.replace(/\r\n/g, "\n").split("\n");
	const quotes: Block[] = [];
	let fence: Fence | undefined;
	let buffer: string[] | undefined;

	const flush = () => {
		if (buffer) {
			quotes.push({ index: quotes.length + 1, lang: "", text: buffer.join("\n") });
			buffer = undefined;
		}
	};

	for (const line of lines) {
		if (fence) {
			if (isFenceClose(line, fence)) fence = undefined;
			continue;
		}
		const open = matchFenceOpen(line);
		if (open) {
			flush();
			fence = open;
			continue;
		}
		const quoted = line.match(/^ {0,3}>(.*)$/);
		if (!quoted) {
			flush();
			continue;
		}
		const content = quoted[1];
		(buffer ??= []).push(content.startsWith(" ") ? content.slice(1) : content);
	}
	flush();
	return quotes;
}

/** The markdown with fenced code blocks removed and blank runs collapsed. */
export function stripCodeBlocks(markdown: string): string {
	const lines = markdown.replace(/\r\n/g, "\n").split("\n");
	const kept: string[] = [];
	let fence: Fence | undefined;

	for (const line of lines) {
		if (fence) {
			if (isFenceClose(line, fence)) fence = undefined;
			continue;
		}
		const open = matchFenceOpen(line);
		if (open) {
			fence = open;
			continue;
		}
		kept.push(line);
	}
	return kept.join("\n").replace(/\n{3,}/g, "\n\n").trim();
}

// ---------------------------------------------------------------------------
// Session helpers
// ---------------------------------------------------------------------------

function assistantText(entry: unknown): string {
	const e = entry as { type?: string; message?: { role?: string; content?: unknown[] } } | undefined;
	if (e?.type !== "message" || e.message?.role !== "assistant" || !Array.isArray(e.message.content)) {
		return "";
	}
	return e.message.content
		.filter((c): c is { type: "text"; text: string } => {
			const part = c as { type?: string; text?: unknown };
			return part?.type === "text" && typeof part.text === "string";
		})
		.map((c) => c.text)
		.join("\n");
}

/** Text of the newest assistant reply that has any (thinking/tool parts ignored). */
export function lastAssistantText(entries: readonly unknown[]): string {
	for (let i = entries.length - 1; i >= 0; i--) {
		const text = assistantText(entries[i]);
		if (text.trim()) return text;
	}
	return "";
}

export function lineCount(text: string): number {
	return text === "" ? 0 : text.split("\n").length;
}

function linesLabel(n: number): string {
	return `${n} line${n === 1 ? "" : "s"}`;
}

/** One picker row: `1. ts (12 lines) const answer = …`. */
export function describeBlock(block: Block, kind: "code" | "quote"): string {
	const lines = lineCount(block.text);
	const first = block.text.split("\n").find((l) => l.trim())?.trim().slice(0, 60) ?? "(blank)";
	const type = kind === "quote" ? "quote" : block.lang || "text";
	return `${block.index}. ${type} (${lines} line${lines === 1 ? "" : "s"}) ${first}`;
}

// ---------------------------------------------------------------------------
// Extension
// ---------------------------------------------------------------------------

type Option = {
	label: string;
	text?: string;
	pick?: { kind: "code" | "quote"; blocks: Block[] };
};

export default function (pi: ExtensionAPI) {
	let busy = false;
	let epoch = 0;

	pi.on("session_start", () => {
		epoch += 1;
		busy = false;
	});
	pi.on("session_shutdown", () => {
		epoch += 1;
		busy = false;
	});

	async function run(ctx: ExtensionContext): Promise<void> {
		if (ctx.mode !== "tui" || !ctx.hasUI) return;
		const runEpoch = epoch;
		const alive = () => epoch === runEpoch;

		const draft = ctx.ui.getEditorText();
		const answer = lastAssistantText(ctx.sessionManager.getBranch());
		const code = extractCodeBlocks(answer);
		const quotes = extractBlockQuotes(answer);
		const prose = code.length > 0 ? stripCodeBlocks(answer) : "";

		const options: Option[] = [];
		if (draft.trim()) {
			options.push({ label: "Prompt (draft)", text: draft });
		}
		if (answer) {
			options.push({ label: "Last answer (full)", text: answer });
			if (prose) options.push({ label: "Last answer (prose only)", text: prose });
		}
		if (code.length === 1) {
			const b = code[0];
			options.push({
				label: `Code block (${b.lang || "text"}, ${linesLabel(lineCount(b.text))})`,
				text: b.text,
			});
		} else if (code.length > 1) {
			options.push({ label: `All code blocks (${code.length})`, text: code.map((b) => b.text).join("\n\n") });
			options.push({ label: "Choose code block…", pick: { kind: "code", blocks: code } });
		}
		if (quotes.length === 1) {
			options.push({ label: `Blockquote (${linesLabel(lineCount(quotes[0].text))})`, text: quotes[0].text });
		} else if (quotes.length > 1) {
			options.push({ label: `All blockquotes (${quotes.length})`, text: quotes.map((b) => b.text).join("\n\n") });
			options.push({ label: "Choose blockquote…", pick: { kind: "quote", blocks: quotes } });
		}

		if (options.length === 0) {
			ctx.ui.notify("Nothing to copy — no draft and no assistant answer yet", "warning");
			return;
		}

		const choice = await ctx.ui.select("Copy to clipboard:", options.map((o) => o.label));
		if (!alive() || choice === undefined) return;
		const option = options.find((o) => o.label === choice);
		if (!option) return;

		let text = option.text;
		if (option.pick) {
			const { kind, blocks } = option.pick;
			const noun = kind === "code" ? "code block" : "blockquote";
			const allLabel = `All ${blocks.length} ${noun}s`;
			const items = [allLabel, ...blocks.map((b) => describeBlock(b, kind))];
			const picked = await ctx.ui.select(`Copy which ${noun}?`, items);
			if (!alive() || picked === undefined) return;
			text = picked === allLabel
				? blocks.map((b) => b.text).join("\n\n")
				: blocks[items.indexOf(picked) - 1]?.text;
		}
		if (text === undefined || text === "") {
			ctx.ui.notify("Nothing to copy — the selection is empty", "warning");
			return;
		}

		try {
			await copyToClipboard(text);
		} catch (error) {
			if (alive()) {
				ctx.ui.notify(`Copy failed: ${error instanceof Error ? error.message : String(error)}`, "error");
			}
			return;
		}
		if (alive()) {
			ctx.ui.notify(`Copied ${linesLabel(lineCount(text))} to clipboard`, "info");
		}
	}

	async function runGuarded(ctx: ExtensionContext): Promise<void> {
		if (busy) return;
		busy = true;
		const runEpoch = epoch;
		try {
			await run(ctx);
		} catch (error) {
			if (epoch === runEpoch && ctx.hasUI) {
				ctx.ui.notify(`Copy failed: ${error instanceof Error ? error.message : String(error)}`, "error");
			}
		} finally {
			if (epoch === runEpoch) busy = false;
		}
	}

	pi.registerShortcut("ctrl+alt+y", {
		description: "Copy prompt, answer, or code blocks to clipboard",
		handler: (ctx) => runGuarded(ctx),
	});
}
