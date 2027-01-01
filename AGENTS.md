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
