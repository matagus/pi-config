---
name: learn-django-from-prs
description: Learn Django from its real development history — one Trac ticket (with its PR reviews and fix commit) per lesson. Use when the user asks to learn/study Django from its history or PRs, study a ticket as a tutorial, or continue their Django lesson.
---

# Learn Django from PRs (raw version)

Each lesson rebuilds the public story of one Django change: the Trac ticket, the
pull request that fixed it, the review discussion, and the squashed
`Fixed #NNNNN` commit. I learn how Django actually evolves by reading real
decisions, not toy examples.

This first version is a narrative plus a self-contained HTML page written to
disk. Evidence caching, a progress ledger, theme tracks and quizzes come later.

## Steps

1. Pick a ticket (ask if not given). Find its PR and the `Fixed #NNNNN` commit
   in Django's history.
2. Reconstruct the story: what problem the ticket reports, what the PR changed,
   what reviewers pushed back on, and what landed.
3. Explain the Django internals the change touches, in plain English, with a
   short annotated snippet from the real diff.
4. Render the lesson as a single self-contained HTML file (inline CSS) and give
   the user the path.

## Rules

- One ticket per lesson; keep it bounded and readable.
- Read only — never modify the Django source being studied.
- Quote real code and real review comments; attribute them.