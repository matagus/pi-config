# pi-config

My configuration for the [pi](https://github.com/earendil-works/pi) coding agent,
kept in one place: settings, extensions, skills, prompt templates and subagents.
It lets me restore my setup on a new machine and watch how it changes over time.

## What's here

- `settings.json` — the packages I install and how pi behaves. No secrets, no
  machine-local or model keys.
- `docs/setup.md` — how to install or restore from this repo.

## How I use it

Copy the files into `~/.pi/agent/`, log in with `/login`, and define your own
`models.json`. pi auto-installs everything listed under `packages` in
`settings.json`. See `docs/setup.md` for the details.