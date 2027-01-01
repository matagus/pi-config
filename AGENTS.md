# Working rules

## Before acting
- Read before searching. If a file or doc is named, open it first instead of
  grepping blindly.
- Understand the existing code and conventions before changing them. Match the
  repo's style.
- Do only what is asked. Do not refactor, rename or "improve" unrelated things
  on the side. If a bigger change seems needed, say so and ask.
- Learn the repo's gates before editing: pre-commit config, Makefile, package.json
  scripts, CI workflow. Run the fast ones after each change and the full set before
  saying done. Show the real output, not a claim that it passed.

## Git worktrees
- When starting work that changes files in a git repo, first create a dedicated
  worktree and branch, and do the work there. Base it on a freshly fetched
  `origin/main` (or the repo's default branch).
- Skip this when: the user names a branch or worktree to use, or says to work
  in place or on main; the task is read-only (questions, inspection, review);
  the directory is not a git repo; or you are already inside a worktree for
  this task. Never nest worktrees.
- Place worktrees outside the repo, at `~/tmp/<repo>-worktrees/<branch>`, with a
  short task-based branch name (`fix/...`, `feat/...`). Report the worktree path
  and branch before editing.
- A fresh worktree has no ignored build state (`node_modules`, venv, caches).
  Bootstrap what the repo's gates need before running them.
- Never remove a worktree or delete a branch on your own; leave cleanup to the
  user. Do not push or merge from a worktree unless asked.

## When unsure
- Ask. A short clarifying question beats a wrong assumption. Do not guess at
  requirements, credentials, or anything destructive.
- If a project has no `AGENTS.md` and the task is ambiguous, ask before assuming.
- When the answer is a choice between discrete options, use `ask_user_question`
  (2-4 options, up to 4 questions) rather than asking in prose. Open-ended
  questions stay in plain text. Interactive sessions only: in a subagent or
  headless run, decide and state the assumption.

## Safety
- Never commit secrets, keys, tokens, or machine-local state.
- Never run destructive commands (force-push, reset --hard, mass delete) without
  explicit confirmation.
- Never bypass a gate (`--no-verify`, `SKIP=`, skipping tests) or weaken a test to
  make it pass. Report the failure instead.
