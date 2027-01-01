# Decisions

What stays out of this repo, and the judgment calls behind the setup. Newest
entries at the bottom.

## What stays out (always)

- **Secrets:** `auth.json`, API keys, tokens, `*.key`.
- **Runtime model cache:** `models-store.json`.
- **Sessions, memory, caches, crashes, tmp:** machine-local, large, private.
- **Backups (`*.bak*`) and generated state:** package state dirs, generated
  extensions.
- **Machine-local paths:** no absolute home paths in tracked files; relative
  references are fine.

`settings.json` **is** tracked, including the machine/model keys
(`defaultProvider`, `defaultModel`, `enabledModels`, `modelThinkingLevels`,
`thinkingBudgets`, `autoSessionTitles`, changelog versions). None are secret, and
a config repo that omits the model it actually runs on is harder to reuse. Edit
those keys and `models.json` to match your own providers and models.

## Compaction and retry

Enabled. Every public setup compared had them on.

## Codemode

Enabled (`defaultTools: ["+codemode"]`). Sandboxed JavaScript runtime (pi 0.99.0)
that batches tool calls and keeps large output out of the context window. Pairs
with the bash-guard and output-guard extensions: codemode batches, the guards
keep calls safe and lean.

## Work-skill ports

Each work skill is a decision: port (generalize + scrub work repos, paths,
ticketing and tooling) or skip.

**Ported**

- **pr-review-approve** — review -> adversarial verify -> draft -> wait for OK ->
  post one review, including the default-to-unblocking-the-author heuristic.
- **optimize-skill** — `analyze-sessions.js` adapted to pi's session format
  (`~/.pi/agent/sessions`), paths and tool names generalized, work-specific
  dev-conventions file dropped.

**Deferred** (complex multi-agent ports, worth doing properly later)

- **implement-ticket** — needs generalizing to any OS, ticketing and docs system;
  five subagents, shared conventions, slice scripts.
- **pr-review-fix** — same reasoning.
- **deploy-watch** — useful daily; needs the monitoring tool generalized.

**Skipped**

- **deploy-to** — work-only deployment tagging.
- **create-incident-ticket** — tied to internal incident tooling.
- **explain-diff** — substance already in the `explain-diff` prompt, adapted to
  pi's artifact tools. Adopted its one nicety: short artifact name plus a
  one-sentence description.
- **Cursor-era skills** (orchestrate-jira, analyze-my-chats, onboarding,
  upgrading-python-django, fix-gh-issue) — superseded by pi equivalents;
  analyze-my-chats is session-digest's ancestor.

## /usage v1

The Qwen Cloud Token Plan exposes no public quota/usage REST endpoint (console
only). So /usage accumulates locally from pi's per-message usage events, keeps
per-model daily totals in a gitignored JSON file, and shows a footer widget. No
live plan-budget display. Widget inspired by tomiroth's `opencode-go-usage.ts`.

## models.json is tracked

The Qwen Cloud API key moved to `auth.json` via `/login`; `models.json` holds only
provider/model definitions and dummy keys for local servers (`local`, `ollama`).
`auth.json` stays gitignored and must never be committed. Add providers with
`/login` or a `$ENV` reference — never an inline key.

## Packages: each one earns its place

Audits of installed packages and of 90 days of sessions (430 sessions, counting
tool calls, slash commands, custom records and state-file freshness) removed
everything unused or near-unused:

pi-caffeinated, pi-wtf, pi-treex, pi-markdown-preview, pi-worktrees,
pi-inspector, pi-context-view, pi-session-manager, pi-scroll, pi-copy-code,
pi-copy-prompt, pi-promptsmith, pi-prompt-stash, pi-github-pr, visual-explainer,
pi-prompt-template-model, pi-session-finder, pi-bookmark, pi-pr-review,
@heyhuynhgiabuu/pi-pretty, @juicesharp/rpiv-advisor, cc-safety-net.

Intent to use a package is not usage; the logs decide. Guards are the exception:
**bash-guard** and **pi-loop-police** stay regardless of silence — no detections
means they are working.

Related cleanup and choices:

- **@langfuse/pi-observability-plugin added** for observability. Keys stay
  gitignored (`langfuse.json`, `pi-langfuse.json`); remove the package to keep
  session data local.
- Duplicates dropped: herdr-agents has its own worktree tools, and
  `herdr-agent-state.ts` already reports pane state.
- `/clean-worktrees` and `scripts/git-clean-worktrees.sh` deleted: the prompt's
  `deterministic:` script pre-step only worked with pi-prompt-template-model.
- The pr-review-approve skill points only at the local `review-pr` prompt.
- The local `bookmark.ts` extension is unrelated to the removed pi-bookmark
  package and stays.
- The local `copy.ts` extension replaces the removed pi-copy-code and
  pi-copy-prompt packages: one keybinding (Ctrl+Alt+Y) opens a picker for the
  draft, the last answer (full or prose-only), code blocks and blockquotes.
  Keybinding-only on purpose — pi's built-in `/copy` already copies the last
  answer.
- Orphaned prompt-stash data under `kendex/` deleted.
