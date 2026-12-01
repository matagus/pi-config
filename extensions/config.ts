/**
 * /config — tabbed session settings modal.
 *
 * Four tabs, styled and keyed like the ask_user_question tool:
 *   Length     word cap for the final answer (existing options + custom + unlimited)
 *   Narration  on/off (silent tool work vs. step-by-step narration)
 *   Thinking   off / minimal / low / medium / high / xhigh / max (model-supported only)
 *   Model      pick from the available (or session-scoped) model catalogue
 *
 * Keys: ←/→ switch tabs · ↑/↓ move · pgup/pgdn page · enter select · esc cancel.
 * Selections are staged per tab; answering the last tab applies everything.
 * Esc cancels without applying anything. Nothing triggers automatically.
 *
 * Length/narration live in this extension (restored from session entries).
 * Model/thinking are owned by pi core (pi.setModel / pi.setThinkingLevel), which
 * records them in session history and restores them on resume.
 */
import type { ExtensionAPI, ExtensionContext, Theme } from "@earendil-works/pi-coding-agent";
import type { Model } from "@earendil-works/pi-ai";
import {
	type Component,
	type Focusable,
	Input,
	type KeybindingsManager,
	Text,
	type TUI,
	truncateToWidth,
	visibleWidth,
	wrapTextWithAnsi,
} from "@earendil-works/pi-tui";

// ---------------------------------------------------------------------------
// Config
// ---------------------------------------------------------------------------
/** Full pi thinking scale (pi-ai's exported ThinkingLevel omits "off"). */
type ThinkingLevel = "off" | "minimal" | "low" | "medium" | "high" | "xhigh" | "max";

/** Numeric word-cap options shown in the Length tab, in order. */
const LIMITS = [50, 100, 200, 300, 500];
const HINTS: Record<number, string> = {
	50: "2-3 sentences",
	100: "one short paragraph",
	200: "a few tight paragraphs",
	300: "about one screen",
	500: "long but bounded",
};
const CUSTOM_MIN = 1;
const CUSTOM_MAX = 100000;
const CUSTOM_PREFIX = "custom:";
const UNLIMITED = "unlimited";

/** All pi thinking levels, weakest to strongest (mirrors pi-ai). */
const LEVELS: ThinkingLevel[] = ["off", "minimal", "low", "medium", "high", "xhigh", "max"];
const LEVEL_HINTS: Record<ThinkingLevel, string> = {
	off: "no reasoning tokens",
	minimal: "lightest reasoning, fastest",
	low: "quick reasoning pass",
	medium: "balanced reasoning",
	high: "deep reasoning",
	xhigh: "extra deep (model permitting)",
	max: "maximum budget (model permitting)",
};

/** Kept as "answer-length" so existing sessions still restore their cap/narration. */
const ENTRY_TYPE = "answer-length";
const STATUS_KEY = "answer-length";

interface StateData {
	active: number | null;
	/** true → suppress step-by-step narration (default). false → allow it. */
	suppressNarration: boolean;
	/** Audit snapshot only; pi core owns the live values. */
	thinking?: ThinkingLevel;
	model?: string;
}

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------
let active: number | null = null;
let suppressNarration = true;
/** Re-entrancy guard for the modal. */
let picking = false;

function directive(words: number): string {
	return `Reply using less than ${words} words in your final answer (tool calls exempt).`;
}
const NARRATION_DIRECTIVE =
	'Work silently: do not narrate steps, plans, or intentions between tool calls (avoid "Now I\'ll…", "Let me…", "Next…"). Use tools directly and give a single concise summary at the end.';

function statusText(): string | undefined {
	const parts: string[] = [];
	if (active !== null) parts.push(`⚖ <${active} words`);
	if (suppressNarration) parts.push("quiet");
	return parts.length ? parts.join(" · ") : undefined;
}
function syncFooter(ctx: ExtensionContext): void {
	try {
		ctx.ui.setStatus(STATUS_KEY, statusText());
	} catch {
		// UI may be tearing down; the status is cosmetic
	}
}
function modelKey(model: Model<any>): string {
	return `${model.provider}/${model.id}`;
}
/** Mirrors pi-ai getSupportedThinkingLevels: non-reasoning → off; null map entries hide a level. */
function supportedLevels(model: Model<any> | undefined): ThinkingLevel[] {
	if (!model?.reasoning) return ["off"];
	return LEVELS.filter((level) => {
		if (level === "off") return true;
		const mapped = model.thinkingLevelMap?.[level];
		if (mapped === null) return false;
		if (level === "xhigh" || level === "max") return mapped !== undefined;
		return true;
	});
}

// ---------------------------------------------------------------------------
// Tabs
// ---------------------------------------------------------------------------
interface Row {
	value: string;
	label: string;
	description: string;
	/** Opens an inline Input instead of staging a value (Length tab only). */
	custom?: boolean;
}
interface Tab {
	header: string;
	title: string;
	rows: Row[];
	initialValue: string;
}
interface ConfigSetup {
	tabs: Tab[];
	models: Model<any>[];
}

function buildSetup(pi: ExtensionAPI, ctx: ExtensionContext): ConfigSetup {
	const lengthRows: Row[] = [
		...LIMITS.map((n) => ({ value: String(n), label: `~${n} words`, description: HINTS[n] })),
		{ value: "custom", label: "Type a number…", description: `any cap (${CUSTOM_MIN}-${CUSTOM_MAX})`, custom: true },
		{ value: UNLIMITED, label: "Unlimited", description: "no length constraint" },
	];
	const narrationRows: Row[] = [
		{ value: "off", label: "Off", description: "silent tool work, one final summary (default)" },
		{ value: "on", label: "On", description: "narrate steps between tool calls" },
	];
	const currentLevel = pi.getThinkingLevel();
	const levels = supportedLevels(ctx.model);
	if (!levels.includes(currentLevel)) levels.unshift(currentLevel);
	const thinkingRows: Row[] = levels.map((level) => ({
		value: level,
		label: level,
		description: LEVEL_HINTS[level],
	}));

	// Mirror the built-in picker: session-scoped models when configured, else the catalogue.
	const scoped = ctx.scopedModels.map((s) => s.model);
	const models: Model<any>[] = scoped.length > 0 ? scoped : ctx.modelRegistry.getAvailable();
	if (ctx.model && !models.some((m) => m.provider === ctx.model!.provider && m.id === ctx.model!.id)) {
		models.unshift(ctx.model);
	}
	const modelRows: Row[] = models.map((m) => ({
		value: modelKey(m),
		label: m.name || m.id,
		description: `${modelKey(m)} · ${Math.round(m.contextWindow / 1000)}k ctx · ${m.reasoning ? "reasoning" : "no reasoning"}`,
	}));

	const tabs: Tab[] = [
		{
			header: "Length",
			title: "Answer length — cap the final reply (tool calls exempt)",
			rows: lengthRows,
			initialValue: active !== null ? String(active) : UNLIMITED,
		},
		{
			header: "Narration",
			title: "Narration — talk between tool calls, or work silently",
			rows: narrationRows,
			initialValue: suppressNarration ? "off" : "on",
		},
		{
			header: "Thinking",
			title: `Thinking level — reasoning budget for ${ctx.model ? modelKey(ctx.model) : "the current model"}`,
			rows: thinkingRows,
			initialValue: currentLevel,
		},
		{
			header: "Model",
			title: "Model — switch the session model",
			rows: modelRows,
			initialValue: ctx.model ? modelKey(ctx.model) : (modelRows[0]?.value ?? ""),
		},
	];
	return { tabs, models };
}

// ---------------------------------------------------------------------------
// Modal component (same look & keys as ask_user_question)
// ---------------------------------------------------------------------------
type BindingId =
	| "tui.select.up"
	| "tui.select.down"
	| "tui.select.pageUp"
	| "tui.select.pageDown"
	| "tui.select.confirm"
	| "tui.select.cancel"
	| "tui.input.submit"
	| "tui.editor.cursorLeft"
	| "tui.editor.cursorRight";

function formatKeybinding(keybindings: KeybindingsManager, binding: BindingId): string {
	const keys = keybindings.getKeys(binding);
	return keys.length > 0 ? keys.join(",") : "unbound";
}

interface ComponentContainer extends Component {
	readonly children: readonly Component[];
}
function isComponentContainer(component: Component): component is ComponentContainer {
	return Array.isArray((component as Partial<ComponentContainer>).children);
}
function containsComponent(container: Component, target: Component): boolean {
	if (container === target) return true;
	if (!isComponentContainer(container)) return false;
	return container.children.some((child) => containsComponent(child, target));
}
/** Terminal rows left for this component, given siblings rendered below it. */
function getAvailableComponentHeight(tui: TUI, component: Component, width: number): number {
	const hostIndex = tui.children.findIndex((child) => containsComponent(child, component));
	if (hostIndex === -1) return tui.terminal.rows;
	const reservedHeight = tui.children
		.slice(hostIndex + 1)
		.reduce((height, child) => height + child.render(width).length, 0);
	return tui.terminal.rows - reservedHeight;
}

interface ConfigComponentOptions {
	tabs: Tab[];
	theme: Theme;
	keybindings: KeybindingsManager;
	getViewportHeight: (width: number) => number;
	requestRender: () => void;
	done: (answers: string[] | null) => void;
}

class ConfigComponent implements Component, Focusable {
	private activeTab = 0;
	private readonly selectedIndex: number[];
	private readonly answers: Array<string | undefined>;
	private enteringCustom = false;
	private customValidationError = false;
	private customInput = new Input();
	private _focused = false;
	private cachedWidth: number | undefined;
	private cachedHeight: number | undefined;
	private cachedLines: readonly string[] | undefined;

	constructor(private readonly options: ConfigComponentOptions) {
		this.answers = options.tabs.map(() => undefined);
		this.selectedIndex = options.tabs.map((tab) => {
			const index = tab.rows.findIndex((row) => row.value === tab.initialValue);
			return Math.max(0, index);
		});
	}

	get focused(): boolean {
		return this._focused;
	}
	set focused(value: boolean) {
		this._focused = value;
		this.customInput.focused = value && this.enteringCustom;
	}

	handleInput(data: string): void {
		const { keybindings, tabs } = this.options;
		const tab = tabs[this.activeTab];

		if (this.enteringCustom) {
			if (keybindings.matches(data, "tui.select.cancel")) {
				this.leaveCustom();
				return;
			}
			if (keybindings.matches(data, "tui.input.submit")) {
				this.submitCustom();
				return;
			}
			const previous = this.customInput.getValue();
			this.customInput.handleInput(data);
			if (this.customInput.getValue() !== previous) this.customValidationError = false;
			this.refresh();
			return;
		}

		if (keybindings.matches(data, "tui.editor.cursorLeft")) {
			this.activateTab(Math.max(0, this.activeTab - 1));
			return;
		}
		if (keybindings.matches(data, "tui.editor.cursorRight")) {
			this.activateTab(Math.min(tabs.length - 1, this.activeTab + 1));
			return;
		}
		if (keybindings.matches(data, "tui.select.up")) {
			this.select(Math.max(0, this.selectedIndex[this.activeTab] - 1));
			return;
		}
		if (keybindings.matches(data, "tui.select.down")) {
			this.select(Math.min(tab.rows.length - 1, this.selectedIndex[this.activeTab] + 1));
			return;
		}
		if (keybindings.matches(data, "tui.select.pageUp")) {
			this.select(Math.max(0, this.selectedIndex[this.activeTab] - this.pageSize()));
			return;
		}
		if (keybindings.matches(data, "tui.select.pageDown")) {
			this.select(Math.min(tab.rows.length - 1, this.selectedIndex[this.activeTab] + this.pageSize()));
			return;
		}
		if (keybindings.matches(data, "tui.select.confirm")) {
			const row = tab.rows[this.selectedIndex[this.activeTab]];
			if (!row) return;
			if (row.custom) {
				this.enterCustom();
				return;
			}
			this.answer(row.value);
			return;
		}
		if (keybindings.matches(data, "tui.select.cancel")) {
			this.options.done(null);
		}
	}

	render(width: number): string[] {
		const renderWidth = Math.max(1, width);
		const viewportHeight = Math.max(1, this.options.getViewportHeight(renderWidth));
		if (this.cachedLines && this.cachedWidth === renderWidth && this.cachedHeight === viewportHeight) {
			return [...this.cachedLines];
		}
		const { tabs, theme, keybindings } = this.options;
		const tab = tabs[this.activeTab];
		const wrapWithPrefix = (prefix: string, text: string): string[] => {
			const prefixWidth = visibleWidth(prefix);
			if (prefixWidth >= renderWidth) return wrapTextWithAnsi(prefix + text, renderWidth);
			const wrapped = wrapTextWithAnsi(text, renderWidth - prefixWidth);
			const continuation = " ".repeat(prefixWidth);
			return wrapped.map((line, index) => `${index === 0 ? prefix : continuation}${line}`);
		};

		const border = theme.fg("borderAccent", "─".repeat(renderWidth));
		const chips = wrapWithPrefix(
			" ",
			tabs
				.map((candidate, index) => {
					const chip = ` ${candidate.header} `;
					if (index === this.activeTab) return theme.bg("selectedBg", theme.fg("accent", chip));
					return theme.fg(this.answers[index] !== undefined ? "success" : "muted", chip);
				})
				.join(" "),
		);
		const title = wrapWithPrefix(" ", theme.fg("text", tab.title));

		const optionLines = tab.rows.map((row, index) => {
			const selected = index === this.selectedIndex[this.activeTab];
			const marker = selected ? theme.fg("accent", "› ") : "  ";
			const label = selected ? theme.fg("accent", row.label) : theme.fg("text", row.label);
			if (row.custom && this.enteringCustom) {
				const labeledPrefix = `${marker}${label}: `;
				const inputPrefix = visibleWidth(labeledPrefix) < renderWidth ? labeledPrefix : "";
				const inputWidth = Math.max(1, renderWidth - visibleWidth(inputPrefix));
				const lines = this.customInput
					.render(inputWidth)
					.map((line) => truncateToWidth(`${inputPrefix}${line}`, renderWidth, ""));
				if (this.customValidationError) {
					lines.push(...wrapWithPrefix("    ", theme.fg("warning", `Enter a whole number between ${CUSTOM_MIN} and ${CUSTOM_MAX}.`)));
				}
				return lines;
			}
			const current = row.value === tab.initialValue ? theme.fg("dim", " (current)") : "";
			return [...wrapWithPrefix(marker, label + current), ...wrapWithPrefix("    ", theme.fg("muted", row.description))];
		});

		const left = formatKeybinding(keybindings, "tui.editor.cursorLeft");
		const right = formatKeybinding(keybindings, "tui.editor.cursorRight");
		const up = formatKeybinding(keybindings, "tui.select.up");
		const down = formatKeybinding(keybindings, "tui.select.down");
		const pageUp = formatKeybinding(keybindings, "tui.select.pageUp");
		const pageDown = formatKeybinding(keybindings, "tui.select.pageDown");
		const confirm = formatKeybinding(keybindings, "tui.select.confirm");
		const submit = formatKeybinding(keybindings, "tui.input.submit");
		const cancel = formatKeybinding(keybindings, "tui.select.cancel");
		const helpText = this.enteringCustom
			? `submit ${submit} • back ${cancel}`
			: `tabs ${left}/${right} • move ${up}/${down} • page ${pageUp}/${pageDown} • select ${confirm} • cancel ${cancel}`;
		const help = wrapWithPrefix(" ", theme.fg("dim", helpText));

		// Window the option rows so the selected row stays visible.
		const fixedHeight = 1 + chips.length + 1 + title.length + 1 + 1 + help.length + 1;
		const available = Math.max(1, viewportHeight - fixedHeight);
		const flat = optionLines.flat();
		let windowLines = flat;
		if (flat.length > available) {
			const selected = this.selectedIndex[this.activeTab];
			const focusStart = optionLines.slice(0, selected).reduce((total, lines) => total + lines.length, 0);
			const selectedHeight = optionLines[selected]?.length ?? 1;
			const idealStart = focusStart - Math.floor((available - selectedHeight) / 2);
			const start = Math.max(0, Math.min(idealStart, flat.length - available));
			windowLines = flat.slice(start, start + available);
		}

		const lines = [border, ...chips, "", ...title, "", ...windowLines, "", ...help, border];
		this.cachedWidth = renderWidth;
		this.cachedHeight = viewportHeight;
		this.cachedLines = lines;
		return [...lines];
	}

	invalidate(): void {
		this.cachedWidth = undefined;
		this.cachedHeight = undefined;
		this.cachedLines = undefined;
	}

	private pageSize(): number {
		// Roughly one screen of two-line rows; exact windowing happens in render().
		return 5;
	}

	private select(index: number): void {
		if (index === this.selectedIndex[this.activeTab]) return;
		this.selectedIndex[this.activeTab] = index;
		this.refresh();
	}

	private activateTab(index: number): void {
		if (index === this.activeTab) return;
		this.leaveCustom(false);
		this.activeTab = index;
		this.refresh();
	}

	private answer(value: string): void {
		this.answers[this.activeTab] = value;
		const next = this.answers.indexOf(undefined);
		if (next === -1) {
			this.options.done(this.answers.map((answer) => answer as string));
			return;
		}
		this.activateTab(next);
	}

	private enterCustom(): void {
		this.enteringCustom = true;
		this.customValidationError = false;
		this.customInput = new Input();
		this.customInput.focused = this._focused;
		this.refresh();
	}

	private leaveCustom(refresh = true): void {
		this.enteringCustom = false;
		this.customValidationError = false;
		this.customInput.focused = false;
		if (refresh) this.refresh();
	}

	private submitCustom(): void {
		const n = Number(this.customInput.getValue().trim());
		if (!Number.isInteger(n) || n < CUSTOM_MIN || n > CUSTOM_MAX) {
			this.customValidationError = true;
			this.refresh();
			return;
		}
		this.leaveCustom(false);
		this.answer(`${CUSTOM_PREFIX}${n}`);
	}

	private refresh(): void {
		this.invalidate();
		this.options.requestRender();
	}
}

/** Open the modal; resolves with the four staged values, or null on cancel. */
async function pickConfig(pi: ExtensionAPI, ctx: ExtensionContext): Promise<{ answers: string[]; models: Model<any>[] } | null> {
	const setup = buildSetup(pi, ctx);
	const answers = await ctx.ui.custom<string[] | null>((tui, theme, keybindings, done) => {
		let settled = false;
		const complete = (result: string[] | null) => {
			if (settled) return;
			settled = true;
			done(result);
		};
		let component: ConfigComponent;
		component = new ConfigComponent({
			tabs: setup.tabs,
			theme,
			keybindings,
			getViewportHeight: (width) => getAvailableComponentHeight(tui, component, width),
			requestRender: () => tui.requestRender(),
			done: complete,
		});
		return component;
	});
	if (!answers) return null;
	return { answers, models: setup.models };
}

// ---------------------------------------------------------------------------
// Apply
// ---------------------------------------------------------------------------
async function applyConfig(pi: ExtensionAPI, ctx: ExtensionContext, answers: string[], models: Model<any>[]): Promise<void> {
	const [lengthAnswer, narrationAnswer, thinkingAnswer, modelAnswer] = answers;

	// Model first so the thinking level clamps against the new model.
	let finalModel = ctx.model;
	const target = models.find((m) => modelKey(m) === modelAnswer);
	if (target && (!ctx.model || modelKey(ctx.model) !== modelKey(target))) {
		const ok = await pi.setModel(target);
		if (ok) finalModel = target;
		else ctx.ui.notify(`No API key for ${modelKey(target)} — model unchanged`, "error");
	}
	if (thinkingAnswer && thinkingAnswer !== pi.getThinkingLevel()) {
		pi.setThinkingLevel(thinkingAnswer as ThinkingLevel);
	}

	active =
		lengthAnswer === UNLIMITED
			? null
			: lengthAnswer.startsWith(CUSTOM_PREFIX)
				? Number(lengthAnswer.slice(CUSTOM_PREFIX.length))
				: Number(lengthAnswer);
	suppressNarration = narrationAnswer === "off";

	pi.appendEntry<StateData>(ENTRY_TYPE, {
		active,
		suppressNarration,
		thinking: pi.getThinkingLevel(),
		model: finalModel ? modelKey(finalModel) : undefined,
	});
	syncFooter(ctx);
	ctx.ui.notify(configSummary(pi, ctx), "info");
}

function configSummary(pi: ExtensionAPI, ctx: ExtensionContext): string {
	const length = active === null ? "unlimited" : `<${active} words`;
	const model = ctx.model ? modelKey(ctx.model) : "none";
	return `Config: ${length} · narration ${suppressNarration ? "off" : "on"} · thinking ${pi.getThinkingLevel()} · ${model}`;
}

async function openConfig(pi: ExtensionAPI, ctx: ExtensionContext): Promise<void> {
	if (ctx.mode !== "tui" || !ctx.hasUI) {
		ctx.ui.notify("/config needs the interactive TUI", "warning");
		return;
	}
	if (picking) return;
	picking = true;
	try {
		const result = await pickConfig(pi, ctx);
		if (result) await applyConfig(pi, ctx, result.answers, result.models);
	} finally {
		picking = false;
	}
}

// ---------------------------------------------------------------------------
// Extension
// ---------------------------------------------------------------------------
export default function config(pi: ExtensionAPI): void {
	// Restore length/narration when a session starts or is resumed. Model and
	// thinking are restored by pi core from session history.
	pi.on("session_start", async (_event, ctx) => {
		active = null;
		suppressNarration = true;
		let restored: StateData | undefined;
		for (const entry of ctx.sessionManager.getBranch()) {
			if (entry.type === "custom" && entry.customType === ENTRY_TYPE) {
				restored = entry.data as StateData | undefined;
			}
		}
		if (restored) {
			active = typeof restored.active === "number" ? restored.active : null;
			suppressNarration = restored.suppressNarration !== false;
		}
		syncFooter(ctx);
	});

	// Inject the cap/narration directives for this run. Append, never replace.
	pi.on("before_agent_start", async (event, ctx) => {
		syncFooter(ctx);
		const parts: string[] = [];
		if (active !== null) parts.push(directive(active));
		if (suppressNarration) parts.push(NARRATION_DIRECTIVE);
		if (parts.length === 0) return undefined;
		return { systemPrompt: `${event.systemPrompt}\n\n${parts.join("\n")}` };
	});

	// /config         open the tabbed modal
	// /config status  show the current settings
	pi.registerCommand("config", {
		description: "Session settings: answer length, narration, thinking level, model (/config [status])",
		getArgumentCompletions: (argumentPrefix) => {
			const prefix = argumentPrefix ?? "";
			return ["status"]
				.filter((v) => v.startsWith(prefix))
				.map((v) => ({ value: v, label: v, description: "show current settings" }));
		},
		handler: async (args, ctx) => {
			const arg = (args ?? "").trim().toLowerCase();
			if (!arg) {
				await openConfig(pi, ctx);
				return;
			}
			if (arg === "status" || arg === "show") {
				ctx.ui.notify(configSummary(pi, ctx), "info");
				return;
			}
			ctx.ui.notify("Usage: /config [status]", "warning");
		},
	});

	// Open the modal without submitting a prompt.
	pi.registerShortcut("ctrl+alt+c", {
		description: "Open session settings (/config)",
		handler: async (ctx) => {
			await openConfig(pi, ctx);
		},
	});

	// Audit trail: render the staged choice inline in the transcript.
	pi.registerEntryRenderer<StateData>(ENTRY_TYPE, (entry, _options, theme) => {
		const words = entry.data?.active;
		const sup = entry.data?.suppressNarration !== false;
		const parts = [typeof words === "number" ? `<${words} words` : "unlimited", `narration ${sup ? "off" : "on"}`];
		if (entry.data?.thinking) parts.push(`thinking ${entry.data.thinking}`);
		if (entry.data?.model) parts.push(entry.data.model);
		return new Text(theme.fg("dim", `  config: ${parts.join(" · ")}`), 0, 0);
	});
}