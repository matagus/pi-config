---
description: Simplifies code for clarity without changing behavior, one tested change at a time. Use when the user invokes /simplify-code or asks to simplify, clean up, de-nest, or reduce complexity in code that already works.
argument-hint: "[file, directory, symbol, or scope] [extra constraints]"
---

# Code Simplification

Simplify code by reducing complexity while preserving **exact** behavior. The goal is not fewer lines — it's code a new team member understands faster than the original. Every change must survive that test.

Scope from the user: `$@`

## Step 1: Establish scope and baseline

1. If `$@` names files, directories, symbols, or inline pasted code, use exactly that scope. If it is empty, default to recently modified code (`git status --short`, `git diff --stat HEAD`, recent commits on the branch) and state the scope you picked before touching anything.
2. Read project conventions first: `AGENTS.md` / `CLAUDE.md` / `CONTRIBUTING.md`, linter and formatter config, and how neighboring code handles the same patterns. Match the project's import ordering, naming, error handling, and type-annotation depth — not your own preferences.
3. Find the verification commands (test suite, lint, typecheck, build) from those files or the project's task runner. Record them; you will run them after every change.
4. Confirm the working tree state with `git status --short`. If there are unrelated uncommitted changes, tell the user and ask whether to proceed on top of them — never stash or revert their work.
5. **Stop and say so** if any of these hold: the code is already clean, you don't yet understand what it does, it is performance-critical and the simpler version would be measurably slower, or the module is about to be rewritten. Do not simplify for its own sake.

If tests cannot be run at all, say that plainly up front and treat every change as unverified — prefer proposing diffs over applying them.

## Step 2: Understand before touching (Chesterton's Fence)

For each candidate, answer before editing:

- What is this code's responsibility? What calls it, and what does it call?
- What are the edge cases and error paths? Which tests define the expected behavior?
- Why might it have been written this way — performance, platform constraint, historical reason? Check `git log`/`git blame` for the original context.

If you can't answer these, read more context. Do not tear down a fence you don't understand.

## Step 3: Identify opportunities

Report a short numbered list of concrete findings (file, line, pattern, proposed simplification) before applying anything. Look for:

| Category | Signals | Simplification |
|----------|---------|----------------|
| Structure | nesting 3+ levels, functions 50+ lines, nested ternaries, boolean flag parameters, repeated conditionals | guard clauses, focused helpers, if/else or lookup maps, options objects, named predicates |
| Naming | `data`/`result`/`temp`, needless abbreviations, a `get_*` that mutates | names that describe content and actual behavior |
| Comments | comments restating *what* the code does | delete them; **keep** comments explaining *why* |
| Redundancy | duplicated 5+ line blocks, dead code, value-free wrappers, factory-for-a-factory, redundant type assertions | extract, remove (after confirming truly dead), inline, direct approach |

Prefer clarity over cleverness: explicit beats compact whenever the compact form needs a mental pause to parse.

Watch for over-simplification: don't inline a helper that gave a concept a name, don't merge unrelated logic, don't remove abstractions that exist for extensibility or testability, and never optimize for line count.

## Step 4: Apply incrementally, verify each change

For **each** simplification, one at a time:

1. Make the single change with the edit tool.
2. Run the project's tests (plus lint/typecheck when cheap).
3. Tests pass → keep it and move to the next. Tests fail → revert that change and reconsider; do not "fix" it by editing tests.
4. Never modify a test to make a simplification pass — that means behavior changed.

Rules:

- Keep refactoring separate from feature or bug-fix work. If the diff mixes them, say so and split.
- No drive-by refactors outside the agreed scope unless the user broadens it.
- **Rule of 500**: if a refactor would touch more than ~500 lines, propose automation (codemod, AST transform, scripted rename) instead of hand edits.
- Never remove or weaken error handling to make code look cleaner.

## Step 5: Verify the whole result

Compare before and after: is it genuinely easier to understand, consistent with the codebase, and is the diff clean and reviewable? If the "simplified" version is harder to follow, revert it — not every attempt succeeds.

Then confirm and report:

- [ ] All existing tests pass **without modification**
- [ ] Build/typecheck succeeds with no new warnings
- [ ] Linter/formatter passes; no style regressions
- [ ] Each change is small and independently reviewable
- [ ] Diff contains no unrelated changes
- [ ] Project conventions followed
- [ ] No error handling removed or weakened; no dead code left behind

Finish with a concise summary: what changed per file, what you deliberately left alone and why, and the exact verification commands you ran with their results. If something is unverified, label it unverified.

## Safety

- Behavior-preserving only: identical outputs, side effects and ordering, error behavior, and edge cases. If unsure a change preserves behavior, don't make it.
- Never edit tests, snapshots, or fixtures to make a simplification pass.
- Never stage, commit, push, stash, reset, or revert the user's work. Leave changes in the working tree unless the user explicitly asks to commit.
- Don't touch generated files, migrations, lockfiles, or vendored code.
- No AI attribution anywhere: no "generated with" lines, no bot `Co-Authored-By` trailers, no AI disclaimers.