# Decisions

What I chose **not** to publish, and why. Also the judgment calls made while
building this repo. Newest entries at the bottom.

## What stays out (always)

- **Secrets:** `auth.json`, API keys, tokens, `*.key`. Never committed.
- **Personal model state:** `models-store.json` (pi's runtime model cache).
  `settings.json` **is** tracked and does carry my machine/model keys —
  `defaultProvider`, `defaultModel`, `enabledModels`, `modelThinkingLevels`,
  `thinkingBudgets`, `autoSessionTitles`, changelog versions. It holds no
  credentials. Everyone's models and providers are different: edit those keys
  and the tracked `models.json` to match yours.
- **Sessions, memory, caches, crashes, tmp:** machine-local state, large and
  private.
- **Backups (`*.bak*`) and generated state:** package state dirs, generated
  extensions, and an old local-model-proxy experiment I removed entirely.
- **Machine-local paths:** no absolute home paths in tracked files. Relative
  references are fine.

## Compaction and retry (this commit)

Every public setup I compared enables compaction and retry; mine had them off.
I'm turning them on here.
## Codemode (this commit)

pi 0.99.0 (Sep 29) shipped codemode: a sandboxed JavaScript runtime that batches
tool calls and keeps large output out of the context window. I'm enabling it now
(`defaultTools: ["+codemode"]`). Earlier commits deliberately left it out — the
feature didn't exist yet. The bash-guard and output-guard extensions I adopted
earlier pair well with it: codemode batches calls, the guards keep them safe and
lean.

## Work-skill ports (from my work backups)

Each work skill is a decision: port (generalize + scrub) or skip. Ports remove
work-specific repos, paths, ticketing and tooling so they read as generic,
useful workflows.

- **implement-ticket — deferred.** I want to port it, but generalized to any OS,
  any ticketing system and any documentation system. It is a complex port (five
  subagents, shared conventions, slice scripts), so I am leaving it for later
  rather than shipping a half-scrubbed version.
- **pr-review-fix — deferred.** Same reasoning as implement-ticket: a multi-agent
  port worth doing properly later, not rushed now.
- **pr-review-approve — ported.** Generalized to pi (subagents, the review-pr
  prompt, ask_user_question) and scrubbed of work repos, paths and tooling. The
  review -> adversarial verify -> draft -> wait-for-OK -> post-one-review flow is
  kept, including the default-to-unblocking-the-author heuristic.
- **deploy-to — skipped.** Work-only deployment tagging; not useful to publish.
- **create-incident-ticket — skipped.** Tied to internal incident tooling; nothing
  generic enough to share without rewriting it entirely.
- **explain-diff (work skill) — reviewed, not ported.** My explain-diff prompt
  already carries its substance (it is clearly derived from it) and is adapted to
  pi's artifact tools. I adopted its one nicety: give the artifact a short name and
  a one-sentence description. No standalone skill needed.
- **deploy-watch — deferred, worth revisiting.** Very useful in my daily work,
  visual and user-friendly. Reconsider porting it later (generalize the monitoring
  tool).
- **Cursor-era skills (orchestrate-jira, analyze-my-chats, onboarding,
  upgrading-python-django, fix-gh-issue) — skipped for now.** Superseded by pi
  equivalents or not needed publicly. analyze-my-chats is the ancestor of
  session-digest, which I already have.

## /usage v1 and the Token Plan quota question

I checked whether the Qwen Cloud Token Plan exposes a quota/usage API endpoint.
Usage and quota are shown in the console only; no public REST endpoint is
documented. So /usage v1 accumulates locally from pi's per-message usage events,
keeps per-model daily totals in a gitignored JSON file, and shows a footer widget.
No live plan-budget display. The raw v0 was my own code; tomiroth's
opencode-go-usage.ts (Nov 22) inspired the footer-widget version.
- **optimize-skill — ported.** Adapted analyze-sessions.js to pi's session format
  (`~/.pi/agent/sessions`) and generalized the skill's paths and tool names to pi.
  The work-specific shared dev-conventions file it used to point to is left out;
  the skill now makes OS-agnostic safe edits.

## Packages: langfuse added

I changed my mind and added @langfuse/pi-observability-plugin for my own
observability. API keys stay gitignored (`langfuse.json`, `pi-langfuse.json`);
remove the package if you don't want session data sent to an external service.

## Package audit: every package should earn its place

Following the DeepakNess lesson, I audited the packages and removed three
novelties I was not really using: pi-caffeinated, pi-wtf and pi-treex. I kept
pi-scroll, pi-inspector and rpiv-advisor, which I do use. A smaller setup is
easier to trust and restore.

## 90-day usage audit: cut twelve unused packages
I analyzed every session from the last 90 days (430 sessions) and counted actual
tool calls, slash-command invocations, custom records and state-file freshness.
Eleven packages showed zero usage and were removed: pi-markdown-preview,
pi-worktrees, pi-inspector, pi-context-view, pi-session-manager, pi-scroll,
pi-copy-code, pi-copy-prompt, pi-promptsmith (already disabled), pi-prompt-stash
and pi-github-pr. The earlier audit kept pi-scroll and pi-inspector on intent;
the logs showed neither was ever opened. pi-session-finder covers session
search, herdr-agents has its own worktree tools, and herdr-agent-state.ts already
reports pane state, so the duplicates went too. visual-explainer went on a
second pass (2 calls in 90 days; the viz-explain-diff template uses pi-artifacts,
not it), and the orphaned prompt-stash data under kendex/ was deleted.
rpiv-advisor was rare but functional, so it stayed. Guards (cc-safety-net,
bash-guard, loop-police) stay regardless of silence — no detections means they
are working.

## models.json is now tracked

I moved the Qwen Cloud API key out of `models.json` into `auth.json` via
`/login`. The file now holds only provider/model definitions and dummy keys
for local servers (`local`, `ollama`), so it is safe to commit. Most public pi
config repos do the same. `auth.json` stays gitignored and must never be
committed. When adding a provider with a real key, use `/login` or a `$ENV`
reference in `models.json` — never an inline key.

## Package audit: five more packages removed

A follow-up audit found five installed packages I never use, so they are gone
to keep this setup as small as possible: pi-prompt-template-model,
pi-session-finder, pi-bookmark, pi-pr-review and @heyhuynhgiabuu/pi-pretty.
Their runtime state (`session-finder/`, `pi-bookmark/`, `pi-pretty/`) went with
them. `/clean-worktrees` and `scripts/git-clean-worktrees.sh` were deleted too:
the prompt's `deterministic:` script pre-step only worked with
pi-prompt-template-model, and I did not use it enough to rewrite it as a plain
prompt. The pr-review-approve skill now points only at the local `review-pr`
prompt, which never needed pi-pr-review. The local `bookmark.ts` extension is
unrelated to the removed pi-bookmark package and stays.

## Package audit: rpiv-advisor and cc-safety-net removed

Same reason as the previous audit: @juicesharp/rpiv-advisor and cc-safety-net
were installed but not used, so they go to keep this setup as minimal as
possible. The earlier audit had kept guards regardless of silence; this round
removes cc-safety-net by explicit choice. bash-guard and pi-loop-police stay.

## Correction: settings.json does track my model keys

The "What stays out" list claimed the machine/model keys in `settings.json` were
not published. That was wrong, and an agent-docs audit caught it. `~/.pi/agent`
is a symlink to this repo, so the live settings file *is* the tracked one:
`defaultProvider`, `defaultModel`, `enabledModels`, `modelThinkingLevels`,
`thinkingBudgets`, `autoSessionTitles` and the changelog versions are all
committed. Only `models-store.json` (pi's runtime cache) stays out.

I am correcting the doc rather than stripping the keys: a config repo whose
settings file omits the model it actually runs on is harder to reuse, and none
of those values are secret. Credentials still live only in gitignored
`auth.json` or `$ENV` references. The list above now says what is true.
