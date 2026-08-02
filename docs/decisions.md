# Decisions

What I chose **not** to publish, and why. Also the judgment calls made while
building this repo. Newest entries at the bottom.

## What stays out (always)

- **Secrets:** `auth.json`, API keys, tokens, `*.key`. Never committed.
- **Personal model setup:** `models.json`, `models-store.json`, and the
  machine/model keys in `settings.json` (`defaultProvider`, `defaultModel`,
  `enabledModels`, thinking budgets, changelog versions, etc.). Everyone's
  models and providers are different; `docs/setup.md` explains how to define
  your own.
- **Sessions, memory, caches, crashes, tmp:** machine-local state, large and
  private.
- **Backups (`*.bak*`) and generated state:** package state dirs, generated
  extensions, and an old local-model-proxy experiment I removed entirely.
- **Machine-local paths:** no absolute home paths in tracked files. Relative
  references are fine.

## Compaction and retry (this commit)

Every public setup I compared enables compaction and retry; mine had them off.
I'm turning them on here.