# Setup

How to install or restore this configuration.

## Restore on a new machine

1. Install pi and log in:

   ```sh
   pi
   /login
   ```

2. Copy the tracked files into `~/.pi/agent/`, keeping their layout:

   ```sh
   cp settings.json zentui.json AGENTS.md ~/.pi/agent/
   cp -r extensions skills prompts agents scripts ~/.pi/agent/
   ```

   Copy what exists in this repo at the point you checked out.

3. Define your own `models.json` — providers and models are personal and are
   never committed here. `/login` creates `auth.json` locally; it is gitignored
   and must never be committed.

4. Start pi. It auto-installs every package listed under `packages` in
   `settings.json` (npm and git packages alike).

## Layout

Files mirror their location under `~/.pi/agent/`, so adopting them is a copy:
`extensions/`, `skills/`, `prompts/`, `agents/`, plus `settings.json`,
`AGENTS.md` and `zentui.json` at the root, and a few plain helpers in `scripts/`.

## What is deliberately not here

`auth.json`, `models.json`, sessions, memory, caches, crashes, `*.bak*` files,
generated state, keys, and absolute home paths. They hold secrets or
machine-local state. See `docs/decisions.md`.

## Package notes

- git packages (`pi-zentui`, `pi-auto-session-titles`, `pi-promptsmith`) install
  from GitHub.
- Some extensions carry their own dependencies (e.g. `bash-guard` uses
  `shell-quote`). pi does **not** auto-install deps for local extensions copied
  into `~/.pi/agent/extensions/` — run `npm install` inside the extension folder
  once after copying, or the extension fails to load with "Cannot find module".
- I audit packages regularly and remove what I don't use — see the audit entry in
  `docs/decisions.md`.