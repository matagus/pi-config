# Inspirations

This is a growing list of Pi setups I learned and got some inspiration from,
and why not, I stole some stuff too.

## How others config and use Pi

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

- **Turn on compaction and retry.** Almost every public setup enables both.
- **`AGENTS.md` is still used.** Global working rules, in plain English.
- **Fewer, well-chosen packages + small custom extensions.** I feel like I'm still exploring Pi's features and
  capabilities even though I've been using it for more than a year now, so I'll keep trying new extensions.
  I just need to make the habit to review my setup periodically and remove those no longer needed.
