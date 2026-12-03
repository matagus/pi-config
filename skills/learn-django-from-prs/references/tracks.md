# Learning tracks (curated ticket sequences)

Default mode is chronological from the ledger cursor. A **track** overrides the
cursor with a curated list of tickets that tell one story across years. Track
lessons still use the full pipeline (evidence.sh, artifact, ledger); the ledger
records `"track":"async"` on each lesson so chronological mode can resume
afterwards.

Use: user says "do the async track", "next async lesson", or names a track.
Resolve each ticket's code commit(s) with `window.sh ticket <N>` before
collecting evidence.

Status flags: `verified` = every ticket confirmed present in local history via
`window.sh ticket`. Keep it that way: never add an unverified number to a
track without running the check.

## Track: async (verified — every ticket has code commits in local history)

The multi-year arc from the async-unsafe guard to an async-capable ORM and auth.

| # | Ticket | Topic |
|---|---|---|
| 1 | #31056 | Escaping the async-unsafe check (env var) — small warm-up |
| 2 | #31224 | Async support for views and middleware — the keystone commit |
| 3 | #31928 | Detecting an async get_response in builtin middlewares |
| 4 | #32299 | Not mutating handlers when marking middleware unused in async context |
| 5 | #33611 | View subclasses defining async method handlers |
| 6 | #33646 | Async-compatible QuerySet interface (aiterator, aget, acount, …) |
| 7 | #33735 | Async StreamingHttpResponse |
| 8 | #34062 | View.http_method_not_allowed() async support |
| 9 | #34391 | Async-compatible auth functions and test clients |
| 10 | #34565 | Async password checking |

Notes: the async story starts *before* 3.0 (channels/ASGI spec work lives in
django/channels and DEP discussions on the Forum). Lesson 1 of this track
should cover the pre-history briefly in §1 from the Trac/Forum evidence rather
than assuming it.

## Track: orm-internals (verified)

| # | Ticket | Topic |
|---|---|---|
| 1 | #31046 | Callables in RelatedManager.add()/create()/set() (descriptor layer) |
| 2 | #12990 | JSONField as a cross-backend model field (field + lookups) |
| 3 | #31060 | Window expressions in conditions outside querysets |
| 4 | #31228 | Aggregates with multiple expressions and no DISTINCT |
| 5 | #31246 | Locking models in select_for_update(of=()) for related fields |
| 6 | #31211 | SearchConfig expression (full-text search plumbing) |
| 7 | #23524 | Per-database TIME_ZONE on PostgreSQL (backend wrapper layer) |

## How to verify and extend a track

```bash
bash scripts/window.sh ticket 30377   # prints code commits + indices, or empty
```

An empty table means the ticket's commits are docs/tests-only, predate BASE
(3.0), or the number is wrong — check `https://code.djangoproject.com/ticket/<N>`
before dropping a track entry. When adding entries, prefer tickets whose commits
have real PR discussion (`evidence.sh collect` → PRs= non-empty).
