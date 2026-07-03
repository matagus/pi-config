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
   cp settings.json zentui.json ~/.pi/agent/        # when present
   cp -r extensions skills prompts agents ~/.pi/agent/
   ```

   Only copy what exists in this repo at the point you checked out.

3. Define your own `models.json` (providers and models are personal and are
   never committed here). Log in with `/login` so `auth.json` is created
   locally — it is gitignored and must never be committed.

4. Start pi. It auto-installs every package listed under `packages` in
   `settings.json` (npm and git packages alike).

## What is deliberately not here

`auth.json`, `models.json`, sessions, memory, caches and any `*.bak*` files are
excluded. They hold secrets or machine-local state. See `docs/decisions.md`.

## Packages at this point

- `context-mode` — keeps large tool output out of the context window.
- `pi-web-access` — web search and page fetching.
- `pi-session-manager` — session browsing and management.
- `pi-scroll` — scrollback navigation.