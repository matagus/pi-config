# pi-config

My configuration for the [pi](https://github.com/earendil-works/pi) coding agent:
settings, custom extensions, skills, prompt templates and subagents, in one place.

## What's here

| Path | What |
|---|---|
| `settings.json` | packages + behavior (no secrets, no machine/model keys) |
| `AGENTS.md` | my global working rules |
| `zentui.json` | TUI customization |
| `extensions/` | custom + adopted extensions, loop-police config |
| `skills/` | personal, work-ported and adopted skills |
| `prompts/` | prompt templates (slash commands) |
| `agents/` | subagent specs (model-tiered) |
| `scripts/` | plain shell helpers (`git-clean-worktrees`) |
| `docs/` | setup, inspirations, decisions |

## How I use it

Copy the files into `~/.pi/agent/`, log in with `/login`, and define your own
`models.json`. pi auto-installs everything under `packages` in `settings.json`.
See `docs/setup.md`.

## Models

I tier models per subagent: a strong model (`qwen4-max`) for planning and review,
cheap fast models for search and implementation. See `agents/` and
`skills/ORCHESTRATOR.md`.

## Docs

- `docs/setup.md` — install / restore
- `docs/inspirations.md` — who I learned from, what I adopted (with credit)
- `docs/decisions.md` — what I kept out, and why