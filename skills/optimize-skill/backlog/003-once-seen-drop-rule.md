# 003 — Soften the "drop anything seen once that cost little" rule

Status: deferred (registered 2026-12-31). Not applied.

## The rule today
Phase 2 ends with: "Keep at most 10, ranked by what they save or prevent. Drop
anything seen once that cost little."

## What was proposed
Drop a once-seen item only if it is cheap AND unlikely to recur. A deterministic
step the model improvises recurs every run; a fixup commit or a mistake in public
history is not "little."

## Why it was suggested (the evidence)
Came out of `/optimize-skill awesome-django:add-posts` on 2026-12-31
(4 runs / 5 invocations, 2026-09-11 → 2026-12-28). The automation lens should
have surfaced "move the deterministic steps to a Python script," but the
once-seen filter killed the candidates before they became questions:

- The byte-level `python3` insertion heredoc was hand-written in exactly one run
  (Dec 28). Seen once → dropped. But insertion is deterministic and happens every
  run; the model improvising it once means it will improvise it again.
- The alphabetical-sort fixup commit happened in exactly one run (Dec 21): a
  first commit "Add 4 articles…", then a second commit "Sort new Contributing
  entries alphabetically within the section." Seen once → treated as low cost.
  But it is a mistake in public repo history, and the mis-sort is a recurring
  risk of LLM-driven insertion.

Both are "seen once" yet neither is "cheap and unlikely to recur." The rule as
written discards them, so the structural script proposal never reached the user.
The user spotted the gap manually and asked for the script separately.

## Why deferred instead of applied
The user applied #1 (force the automation pass), #2 (improvisation as evidence)
and #4 (rank prevention alongside savings) now, and held #3. #1 and #2 partly
compensate: they make the candidate surface even if the drop rule still filters
it. Revisit #3 if a future run shows the drop rule still killing a recurring
deterministic step that #1/#2 surfaced.

## Pointers
- Findings from that run:
  `~/.pi/agent/tmp/optimize-skill/awesome-django-add-posts/findings.md`
  (finding 5 = sort fixup; the "Dropped" list and the script discussion).
- Sessions: awesome-django-articles, 2026-12-21 and 2026-12-28.
- Sibling changes applied the same day: SKILL.md Phase 2 (#1, #2, #4).