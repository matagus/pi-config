# pi-config

My **always evolving** setup for the [pi](https://github.com/earendil-works/pi)
coding agent: settings, extensions, skills, slash commands and subagents, in one repo.
It's a personal config, not a starter kit — take what's useful, leave the rest.

## Quick start

Files mirror their location under `~/.pi/agent/`, so setup is a copy:

```sh
# 1. Copy the config (from a checkout of this repo)
cp settings.json zentui.json AGENTS.md models.json ~/.pi/agent/
cp -r extensions skills prompts agents scripts ~/.pi/agent/

# 2. Install deps for local extensions — pi won't do this for you
(cd ~/.pi/agent/extensions/bash-guard && npm install)

# 3. Start pi and log in to your providers
pi
/login
```

Two things to know:

- [models.json](models.json) is tracked and holds **no real keys**. Edit it to
  match your providers; credentials live in `auth.json` (created by `/login`,
  gitignored) or in `$ENV` references.
- pi auto-installs every package listed in [settings.json](settings.json) on
  startup — npm and git packages alike.

**Check it worked:** pi starts with no red load errors, and `/usage` shows a
footer widget. Full runbook: [docs/setup.md](docs/setup.md).

## What's here

| Path | What |
|---|---|
| [settings.json](settings.json) | packages + behavior (compaction, retry and codemode on) |
| [models.json](models.json) | provider + model definitions, no real keys |
| [AGENTS.md](AGENTS.md) | my global working rules |
| [zentui.json](zentui.json) | TUI customization for [pi-zentui](https://github.com/lmilojevicc/pi-zentui) |
| [extensions/](extensions/) | small custom + adopted extensions |
| [skills/](skills/) | workflows pi loads when the task matches |
| [prompts/](prompts/) | slash-command templates |
| [agents/](agents/) | subagent specs, model-tiered |
| [scripts/](scripts/) | plain helpers: `git-clean-worktrees.sh`, `add_posts.py` |
| [docs/](docs/) | setup, inspirations, decisions |

## Extensions

Small tools that change how pi behaves day to day.

| Extension | What it does |
|---|---|
| [bash-guard](extensions/bash-guard/) | Hard-blocks catastrophic shell commands (`rm -rf`, force-push, `sudo`, disk wipes). `/bash-guard` opts into a Run/Abort dialog for risky ones. Subagents get the hard-block floor, no prompts. |
| [output-guard](extensions/output-guard/) | Big tool results spill to a temp file; the model sees a head/tail preview and reads the rest on demand. Keeps the context window lean. |
| [rewind](extensions/rewind/) | Every prompt is a checkpoint. `/rewind` (or Esc Esc) restores code and conversation to before any prompt — Claude Code's undo, for pi. |
| [usage.ts](extensions/usage.ts) | `/usage`: tokens and cost in a footer widget, with per-model daily history (local, gitignored). Provider-agnostic. |
| [config.ts](extensions/config.ts) | `/config`: tabbed modal for answer length, narration, thinking level and model. Nothing applies until you confirm. |
| [bookmark.ts](extensions/bookmark.ts) | `/bookmark [label]`: label the last answer so you can find it again in `/tree`. |
| [pi-loop-police/](extensions/pi-loop-police/) | My tuned config for the [pi-loop-police](https://www.npmjs.com/package/pi-loop-police) package. |

bash-guard, output-guard and rewind are adapted from
[logxdx/pi-config](https://github.com/logxdx/pi-config); commit-staged and
task-breakdown come from [tomiroth/dotfiles](https://github.com/tomiroth/dotfiles).

## Skills & slash commands

Two kinds of workflow, grouped together by the job you're doing. **Skills**
([skills/](skills/)) load automatically when a task matches — force one with
`/skill:name`. **Slash commands** ([prompts/](prompts/)) are templates you run
as `/name`.

### Plan & ship code

Roughly the life of a change: plan it, commit it, ship it, sync up, tidy up.

| Skill or command | Reach for it when… |
|---|---|
| [/skill:task-breakdown](skills/task-breakdown/) | a task needs small ordered steps and check-ins before you start (manual use only) |
| [/skill:commit-staged](skills/commit-staged/) | you want a careful commit: review staged changes, draft the message, wait for your OK |
| [/branch-commit-and-push](prompts/branch-commit-and-push.md) | you're shipping current work: branch off main, commit, push, open a PR with [gh](https://cli.github.com/) |
| [/rebase-onto-main](prompts/rebase-onto-main.md) | your branch fell behind: refresh main and rebase; asks before resolving tricky conflicts |
| [/sync-main-after-merge](prompts/sync-main-after-merge.md) | your PR merged on GitHub: update main, delete the local branch |
| [/clean-worktrees](prompts/clean-worktrees.md) | merged worktrees piled up (`--dry-run` to preview); wraps [git-clean-worktrees.sh](scripts/git-clean-worktrees.sh) |

### Review & explain

| Skill or command | Reach for it when… |
|---|---|
| [/review-changes](prompts/review-changes.md) | you want local changes reviewed in chat as conventional comments; nothing posted |
| [/skill:pr-review-approve](skills/pr-review-approve/) | you're reviewing someone's PR end to end: findings adversarially verified, a decision drafted, one review posted after your OK |
| [/review-pr](prompts/review-pr.md) | you want a careful human-style PR review; comments post in your own words |
| [/explain-diff](prompts/explain-diff.md) | you want a rich HTML explanation of a change, branch or PR |
| [/viz-explain-diff](prompts/viz-explain-diff.md) | the same, but visual and concise |
| [/simplify-code](prompts/simplify-code.md) | working code needs simplifying for clarity, one tested change at a time |

### Testing & QA

| Skill or command | Reach for it when… |
|---|---|
| [/skill:integration-tests-for-rust](skills/integration-tests-for-rust/) | a Rust crate needs real integration tests, hardened against flakes and leaked processes |
| [/skill:web-qa](skills/web-qa/) | a website needs auditing: links, images, speed, mobile overflow, rendered UX — with a private HTML report |
| [/qa-site](prompts/qa-site.md) | you want that audit now — the slash front-end to [/skill:web-qa](skills/web-qa/) |

### Learning from real projects

Both render interactive HTML lessons and remember where you left off.

| Skill or command | Reach for it when… |
|---|---|
| [/skill:learn-rust-from-history](skills/learn-rust-from-history/) | you want to learn [Rust](https://www.rust-lang.org/) by walking a real repo's git history, lesson by lesson |
| [/skill:learn-django-from-prs](skills/learn-django-from-prs/) | you want to learn [Django](https://www.djangoproject.com/) from its Trac tickets and PR reviews, one story per lesson |

### My personal roadmap

These three drive my `personal-improvement/` repo (a 2027 staff-engineer plan).
They're personal — borrow the idea, not the paths.

| Skill or command | Reach for it when… |
|---|---|
| [/skill:year-digest](skills/year-digest/) | weekly or monthly review: derives progress from repos and notes, builds the visual board |
| [/skill:next-advisor](skills/next-advisor/) | "what should I do next?" — scored options, one concrete first step |
| [/skill:opportunity-scout](skills/opportunity-scout/) | job dumps go in, a demand profile comes out: what the market wants vs my skills |

### Housekeeping & one-offs

Keeping pi and my side projects tidy.

| Skill or command | Reach for it when… |
|---|---|
| [/skill:session-digest](skills/session-digest/) | you're catching up after time away: what was I working on, per project, with resume commands |
| [/skill:optimize-skill](skills/optimize-skill/) | a skill keeps misbehaving: tune it from the evidence of its own past runs |
| [/create-prompt](prompts/create-prompt.md) | you want a new slash command: scaffolds a prompt template, global or per-project |
| [/awesome-django:add-posts](prompts/awesome-django:add-posts.md) | you're curating awesome-django-articles: adds article links with mandatory link checks |

## Packages

Nineteen packages, audited every ~90 days — each one earns its place or gets cut.

| Package | What it adds |
|---|---|
| [context-mode](https://www.npmjs.com/package/context-mode) | sandboxed code execution + search that keep big output out of context |
| [cc-safety-net](https://www.npmjs.com/package/cc-safety-net) | blocks destructive commands and secret-file access |
| [pi-loop-police](https://www.npmjs.com/package/pi-loop-police) | detects and interrupts tool-call and thinking loops in real time |
| [@juicesharp/rpiv-advisor](https://www.npmjs.com/package/@juicesharp/rpiv-advisor) | a second opinion from a stronger model before the agent acts |
| [@jyooi/pi-ask-user-question](https://www.npmjs.com/package/@jyooi/pi-ask-user-question) | structured questions with selectable options |
| [pi-web-access](https://www.npmjs.com/package/pi-web-access) | web search, URL fetching, GitHub cloning, PDF and video tools |
| [pi-pr-review](https://www.npmjs.com/package/pi-pr-review) | parallel tiered PR review with gated publishing |
| [@narumitw/pi-lsp](https://www.npmjs.com/package/@narumitw/pi-lsp) | language-server diagnostics and fixes |
| [@thunstack/pi-task-list](https://www.npmjs.com/package/@thunstack/pi-task-list) | Claude Code-style task checklist |
| [pi-prompt-template-model](https://www.npmjs.com/package/pi-prompt-template-model) | prompt templates with model selection and deterministic pre-steps |
| [pi-herdr-agents](https://www.npmjs.com/package/pi-herdr-agents) | async subagents, optionally in isolated git worktrees |
| [pi-herdr-status](https://www.npmjs.com/package/pi-herdr-status) | reports model/status to the Herdr sidebar |
| [pi-session-finder](https://www.npmjs.com/package/pi-session-finder) | `/find`: full-text search across every past session, then jump to it |
| [pi-bookmark](https://www.npmjs.com/package/pi-bookmark) | `/pin` and `/bookmarks`: pin sessions, resume from any workspace |
| [pi-auto-session-titles](https://github.com/edxeth/pi-auto-session-titles) | names sessions automatically |
| [pi-zentui](https://github.com/lmilojevicc/pi-zentui) | TUI theming and layout (see [zentui.json](zentui.json)) |
| [@heyhuynhgiabuu/pi-pretty](https://www.npmjs.com/package/@heyhuynhgiabuu/pi-pretty) | highlighted file reads, colored bash output, tree listings |
| [@jakeryderv/pi-artifacts](https://www.npmjs.com/package/@jakeryderv/pi-artifacts) | portable HTML/markdown artifacts with a viewer |
| [@langfuse/pi-observability-plugin](https://www.npmjs.com/package/@langfuse/pi-observability-plugin) | traces turns and tool calls to [Langfuse](https://langfuse.com/) |

## Subagents & models

Thirteen specs in [agents/](agents/), spawned through
[pi-herdr-agents](https://www.npmjs.com/package/pi-herdr-agents). Each pins a
model by job — strong models think, cheap models do:

| Tier | Model | $/M in → out | Agents |
|---|---|---|---|
| Strong | `qwen4-max` | 1.50 → 4.50 | plan, reviewer, debugger |
| Mid | `deepseek-v4-pro-0813` | 0.954 → 2.862 | general-purpose, refactor, test |
| Fast | `deepseek-v4-flash-0731` | 0.33 → 0.99 | researcher, documenter, migrator |
| Cheapest | `qwen3.8-flash` | 0.15 → 0.47 | explore, implementer, linter, htmx-specialist |

Prices per million tokens, from [models.json](models.json). The ordering is
the point: on output tokens `qwen3.8-flash` is ~2× cheaper than
DeepSeek-V4-Flash and ~6× cheaper than V4-Pro — the cheap tiers really are cheap.

Using your own providers? Edit the `model:` field in each file — the tiers are
the idea, the names are mine. [skills/ORCHESTRATOR.md](skills/ORCHESTRATOR.md)
is the delegation guide: which agent for which job, and when to orchestrate at all.

## Secrets & machine state

`auth.json`, sessions, caches and usage history are gitignored — secrets and
machine-local state never land here. [models.json](models.json) is the one
model file that's tracked, and it carries no real keys. The full list of what
stays out, and why: [docs/decisions.md](docs/decisions.md).

## Docs

- [docs/setup.md](docs/setup.md) — install / restore, package gotchas
- [docs/inspirations.md](docs/inspirations.md) — the setups I learned from
- [docs/decisions.md](docs/decisions.md) — what I kept out, and why
