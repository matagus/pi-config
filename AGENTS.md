# Working rules

These are my global rules for pi. They apply to every project unless a project's
own `AGENTS.md` says otherwise.

## Language
- Write in plain English. Short sentences. No filler, no hype, no "AI-slop"
  phrasing. Explain things so a tired person can follow them.
- Commit messages, docs and comments: brief but complete. Say what changed and
  why, not a wall of text.

## Before acting
- Read before searching. If a file or doc is named, open it first instead of
  grepping blindly.
- Understand the existing code and conventions before changing them. Match the
  repo's style.
- Do only what is asked. Do not refactor, rename or "improve" unrelated things
  on the side. If a bigger change seems needed, say so and ask.

## When unsure
- Ask. A short clarifying question beats a wrong assumption. Do not guess at
  requirements, credentials, or anything destructive.
- If a project has no `AGENTS.md` and the task is ambiguous, ask before assuming.

## Safety
- Never commit secrets, keys, tokens, or machine-local state.
- Never run destructive commands (force-push, reset --hard, mass delete) without
  explicit confirmation.
- Nothing leaves the machine (push, PR, deploy, external call) unless I say so.

## Attribution
- When I copy or adapt someone else's code, name the author in the commit message
  and in `docs/inspirations.md`.