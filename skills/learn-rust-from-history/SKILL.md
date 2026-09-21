---
name: learn-rust-from-history
description: Learn Rust by working through a real repository's git history in ordered lessons. Use when the user asks to learn/study/practice Rust from a repo, review commits as a tutorial, or continue their Rust lesson.
---

# Learn Rust from history (raw version)

Turn a real Rust repository's git history into a sequence of short lessons. Each
lesson covers a small, coherent set of commits and explains what changed and why,
so I learn idiomatic Rust from code that actually evolved.

This first version keeps it simple: a narrative plus a self-contained HTML page
written to disk. Doc cross-links, a progress ledger and quizzes come later.

## Steps

1. Pick the repository (ask if not given) and read its recent history:
   `git log --oneline` and per-commit diffs.
2. Group commits into small lessons by topic and size — a lesson should be
   readable in a few minutes, not a dump of hundreds of commits.
3. For each lesson, write:
   - what the project is and how it works at that point (plain English),
   - what changed in these commits and why,
   - one or two annotated code snippets worth studying.
4. Render the lesson as a single self-contained HTML file (inline CSS) and give
   the user the path. Keep the prose short and concrete.

## Rules

- Work in order, oldest lesson first, unless the user asks to jump.
- Do not modify the repository being studied — read only.
- Quote real code from the commits; do not invent examples.