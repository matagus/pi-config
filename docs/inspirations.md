# Inspirations

Setups I studied and what I took from each. I copy or adapt code with the
author named here and in the commit message. This list grows as I adopt things.

## The setups I compared

1. **[tomiroth/dotfiles](https://github.com/tomiroth/dotfiles)** — minimalist and
   TUI-heavy. Only a handful of packages; the rest is small custom extensions.
   Config managed with GNU Stow and a clean filter that strips machine-local keys
   from `settings.json`. Lesson: build your own small tools instead of installing
   everything, and keep secrets out with a clean filter.

2. **[mrgoonie/zuey-pi-setup](https://github.com/mrgoonie/zuey-pi-setup)** — the
   "export everything" approach. A config mirror with backup/restore scripts, an
   exclusion manifest, and a verification step. Compaction and retry both on.
   Lesson: a formal backup/restore workflow and an explicit exclusion list keep a
   big setup portable.

3. **[logxdx/pi-config](https://github.com/logxdx/pi-config)** — the repo *is*
   `~/.pi`. Lots of custom extensions for safety and context control, plus
   subagents. Lesson: small guard extensions are cheap and worth writing; but a
   direct clone needs discipline to keep generated state and secrets out.

4. **[vedang/dotagents](https://github.com/vedang/dotagents)** — the power user.
   Multi-provider, a skill catalog, symlinks from a separate config directory.
   Lesson: a catalog and symlinks scale, but watch for absolute paths in
   generated files.

5. **[setwhite/pi-setup](https://github.com/setwhite/pi-setup)** — the
   beginner-friendly starter kit. Placeholders like `<your-provider>` instead of
   real values, and a great `AGENTS.md` template. Lesson: placeholders make a
   config safe to share.

6. **[DeepakNess — Setting Up and Using the Pi Coding Agent](https://deepakness.com/blog/pi-agent-setup/)**
   — the deliberate minimalist. Two packages, a couple of hand-written
   extensions, and a rule to uninstall anything that doesn't earn its place.
   Lesson: "The simpler the setup, the better." Audit packages regularly.

## What I'm taking from all of them

- **Turn on compaction and retry.** Almost every public setup enables both; mine
  had them off. This commit turns them on.
- **Write an `AGENTS.md`.** Global working rules, in plain English.
- **Fewer, well-chosen packages + small custom extensions.** I'll audit what I
  actually use instead of collecting packages.
- **Keep secrets and machine-local state out.** No `auth.json`, no `models.json`,
  no model/provider keys in `settings.json`, no absolute home paths.
- **Attribute what I copy.** Anything adopted names its author here and in the
  commit message.

Specific adoptions are credited in the commits that add them and listed below as
they land.

## Adopted code

Code I copied or adapted, with the author named.

- **bash-guard** — adopted from
  [logxdx/pi-config](https://github.com/logxdx/pi-config)
  (`agent/extensions/bash-guard`). Author: logxdx. Confirms dangerous shell
  commands before they run.
- **output-guard** — adopted from
  [logxdx/pi-config](https://github.com/logxdx/pi-config)
  (`agent/extensions/output-guard`). Author: logxdx. Spills large tool results
  to a file and keeps only a head/tail preview in context.

- **rewind** — adopted from
  [logxdx/pi-config](https://github.com/logxdx/pi-config)
  (`agent/extensions/rewind`). Author: logxdx. Checkpoints before each prompt
  and restores code/conversation to an earlier point.
- **commit-staged** — adopted from
  [tomiroth/dotfiles](https://github.com/tomiroth/dotfiles)
  (`dot-pi/agent/skills/commit-staged`). Author: tomiroth. Reviews staged changes,
  drafts the commit message, and waits for explicit approval before committing.
- **task-breakdown** — adopted from
  [tomiroth/dotfiles](https://github.com/tomiroth/dotfiles)
  (`dot-pi/agent/skills/task-breakdown`). Author: tomiroth. Breaks a task into an
  ephemeral Markdown checklist and works through it one step at a time.
- **opencode-go-usage.ts (inspiration for /usage)** — my /usage extension was
  inspired by [tomiroth/dotfiles](https://github.com/tomiroth/dotfiles)
  (`dot-pi/agent/extensions/opencode-go-usage.ts`), author tomiroth, which shows
  subscription usage inside pi. My version is provider-agnostic and accumulates
  locally from pi's usage events.

## The pattern I settled on

Study a few real setups, take what fits, and credit it. Build small custom tools
where the ecosystem doesn't fit. Keep secrets and machine-local state out. Audit
packages so each one earns its place.
