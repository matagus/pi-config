---
name: learn-django-from-prs
description: "Learn Django from its real development history: one Trac ticket (with its PR reviews and squashed `Fixed #NNNNN` commits) per lesson, bounded at the Django 3.0 release. Each lesson rebuilds the public story of a change and renders an interactive HTML artifact; evidence is cached per ticket and progress is tracked in a durable ledger with a resume cursor, theme tracks (async, ORM internals), overlap rejection and quiz scores. Use when the user asks to learn/study/practice Django from its history or PRs, continue their Django lesson, study a specific ticket or PR as a tutorial, follow a theme track, resume where they left off, ask what Django was like at a commit, or check lesson progress."
---

# Django lessons from tickets and PRs

Teach Django from the evolution of the repository the user is standing in.
History is bounded below at the **Django 3.0 release** (`BASE`, resolved by
`window.sh` to the "Finalized release notes for Django 3.0" commit on HEAD) —
earlier history is out of scope unless the user explicitly jumps there. Each
invocation produces **one lesson** covering one ticket's worth of change,
rendered as a portable artifact, and recorded in a durable ledger.

Read `references/lesson-template.md`, `references/django-doc-links.md`, and
`references/tracks.md` before generating a lesson. All live next to this file.

The unit of a lesson is a **ticket, not a PR**: Django squashes PRs into
`Fixed #NNNNN` commits, the design debate lives in Trac, and one ticket can
span several commits (`Fixed` + `Refs`). Anchor on the ticket; collect every
PR and commit that belongs to it.

## Commands the user means

| User says | Do |
|---|---|
| `/skill:learn-django-from-prs`, "next lesson", "continue" | Lesson at the ledger cursor (`next`) |
| "do the async track" / "next track lesson" | Lesson from `references/tracks.md`, in track order |
| "ticket #31046" / "lesson about PR #12161" | `window.sh ticket <N>` (for a PR, resolve its ticket via `gh api repos/django/django/pulls/<N>`) then teach it |
| "next 25" / "bigger window" | Same, but raise the commit budget |
| "lesson 7" / "revisit lesson 7" | Show that lesson's artifact; re-render if files moved |
| "jump to <sha>" / "start from 4.2" | `jump` mode from that commit (for a release: the sha of its "Finalized release notes" successor — find with `git log --grep 'Finalized release notes for Django 4.2'`) |
| "where am I?" / "progress" | `status` only, no artifact |
| "what was Django like at this point?" | Print section 2 of the latest lesson verbatim; no new artifact |
| "reset" | Clear cursor, keep lesson history |
| "list lessons" | Ledger summary table |
| "re-fetch evidence for ticket N" | `evidence.sh clean N && evidence.sh collect <sha> N` |

## Sizing a lesson: one ticket, bounded

The default lesson is **one ticket**: all code commits whose subject names it
(`window.sh ticket <N>` lists them; `peek`'s `tkt` column finds them in
sequence). Adjacent `Refs #N` commits for the same ticket belong in the same
lesson. Budget targets:

| Signal | Interpretation |
|---|---|
| one `Fixed #N` commit, net < 200 | Comfortable single lesson |
| ticket spans several commits, cumulative net ≈ 300–700 | One lesson; the ticket *is* the theme |
| single commit net > 900 (feature landing) | That ticket alone is a lesson; close-read only its core files |
| several tiny consecutive tickets in one subsystem | May bundle into one thematic lesson; record both ticket numbers |
| `merge=1` rows | Conflict-resolution noise; absorb or skip, never end on them |
| Hard ceiling | 15 commits, even if under budget — split larger themes |

Prefer **thematic closure**: end where the ticket's story is complete, and say
why when the budget and the theme disagree. State the decision explicitly to
the user before generating: `"ticket #31046 (2 commits, ~52 net lines):
callables in RelatedManager; small but the review thread is rich, so it stands
alone."`

Skip pure-translation, pure-docs, and version-bump commits — the default
pathspec (`django/*` minus `django/conf/locale`) already excludes the worst
offenders.

## Procedure for a new lesson

1. **Get the churn data and pick the window.** From the repo root:
   ```bash
   bash scripts/window.sh status     # facts + BASE + current cursor
   bash scripts/window.sh peek       # ~25 commits of churn: idx sha8 files plus minus net newmod tkt merge lin subject
   ```
   Resolve `scripts/` relative to this skill's directory. Apply the budget
   table and choose `end_idx`. Honour the `lin` column: `lin=0` means history
   order and ancestry diverge there; prefer windows of all `lin=1`, else expect
   `DIFF_MODE=per-commit-aggregate` and read per-commit diffs, never `RANGE`.
   Then materialise the window:
   ```bash
   bash scripts/window.sh at <start_idx>   # or: first N | jump <ref> N
   ```
   which returns `RANGE`, `WINDOW_FIRST_SHA`, `WINDOW_LAST_SHA`,
   `WINDOW_LINEAR`, `DIFF_MODE`, the Django `VERSION` at window end, `RELEASE=`
   (the release the window lands in), largest-changed files, and new files.
   If `REACHED_END=1`, offer `jump` or a track.

2. **Collect the public evidence for the ticket(s) in the window.**
   ```bash
   bash scripts/evidence.sh collect <sha>            # ticket auto-parsed from subject
   bash scripts/evidence.sh show <ticket>            # what was cached + counts
   ```
   This caches into `state/evidence/ticket-<N>/`: Trac ticket HTML, PR list
   (`prs.json`), PR body/reviews/comments/review-comments JSON, commit meta and
   stat, and `followups.txt` (every later commit mentioning the ticket).
   Requires authenticated `gh`; failures degrade to `.error` files — teach
   from what exists and say what could not be fetched.
   Then **read the evidence**: extract from the Trac HTML the problem
   statement, timeline, and design debate; from the PR JSONs the review
   positions and the decisive comments. Quote sparingly, always with the
   permalink from the cached JSON (`html_url`). Never paraphrase a position
   nobody took.

3. **Forum and wider search (bounded).** One search per lesson, keyed on the
   feature name, not the ticket number:
   ```bash
   bash scripts/evidence.sh forum "<feature terms>"
   ```
   Only follow up (fetch a topic, search django-developers, look for a DEP) if
   the first search shows a real design thread. **If nothing relevant is found,
   record the silence** in §10 ("Forum search '<query>': no related threads")
   and move on — most bugfixes were never debated in public, and inventing
   relevance is the failure mode this rule exists to prevent.

4. **Read the actual code.** For each significant file in the window:
   ```bash
   git show <last_sha>:<path>            # full file as it stood at window end
   git diff <RANGE> -- <path>            # what this window did to it
   ```
   Pick 3–5 snippets that are *exemplary or instructively bad*. Copy them
   verbatim; record `path:line @ sha` for each. Prefer snippets that expose ORM
   descriptors, query compilation, middleware protocol, form/widget plumbing,
   or the sync/async boundary. For a large feature commit, close-read the core
   files and merely list the rest.

5. **Write the snapshot.** What Django *is* at `WINDOW_LAST_SHA`: what the
   touched subsystem does, roughly how it works, what it still lacks. Read the
   state as of that commit — `git show <last_sha>:django/__init__.py` for the
   VERSION, `git ls-tree` for the modules, `docs/releases/<X.Y>.txt` for
   context — never from HEAD, never from today's docs. Under 150 words,
   counted; prose only. This becomes section 2.

6. **Choose the concept.** Exactly one Django concept the window teaches,
   tier-appropriate (early lessons → core concepts: lazy QuerySets, the
   request/response cycle; later → subtler ones: descriptor protocol, query
   compiler, async adapters). Reuse a name only when deliberately building on
   a prior lesson; check the ledger first.

7. **Author the artifact.** Follow `references/lesson-template.md` precisely:
   `scaffold_artifact({ type: "html", title })`, then `python3
   scripts/doclinks.py css <bundle>/index.html` for the canonical stylesheet.
   Write `index.html` as a **fragment** (no `<!doctype>`/`<html>`/`<body>` —
   a full document loses Pico, Mermaid, and hljs), hand-linking versioned doc
   references (`/en/<RELEASE>/…`) and evidence permalinks as you go. Ten
   sections in order: story, snapshot, module map, code close-read, decisions
   & tradeoffs, concept deep-dive, reviewer's chair, critique & aftermath,
   quiz, sources & evidence. Then run, in this order:
   ```bash
   python3 scripts/highlight_lesson.py <bundle>/index.html   # syntax colouring
   python3 scripts/doclinks.py inject  <bundle>/index.html   # generic terms you missed
   python3 scripts/doclinks.py check   <bundle>/index.html   # hrefs + fragments resolve
   python3 scripts/doclinks.py audit   <bundle>/index.html   # density, malformed links
   ```
   `check` and `audit` are render gates: both must exit 0 before
   `render_artifact({ id })`. Fix every `details.errors` and every `csp/*`
   warning (authored JS does not run in the viewer). Quiz is CSS-only
   `<details>` + radio reveal, up to 5 questions, at least one testing the
   decision rather than the code.

8. **Commit the lesson to the ledger.**
   ```bash
   bash scripts/ledger.sh lesson django '{"windowStart":A,"windowEnd":B,
     "firstSha":"...","lastSha":"...","title":"...",
     "ticket":31046,"prs":[12161],"release":"3.1","concept":"descriptor protocol",
     "track":null,"artifactId":"...","modules":["related_descriptors.py"],
     "quizTotal":5,"snapshotWords":87,
     "churn":{"netLines":52,"commits":2},
     "sizeRationale":"single ticket, rich review thread, stands alone",
     "evidence":{"trac":true,"prs":1,"forum":"no related threads"},
     "docLinks":23}'
   ```
   `lesson` advances the cursor to `lastSha` automatically and **rejects a
   window overlapping an already-recorded lesson**; a deliberate repeat needs
   `"allowOverlap":true`. Track lessons record `"track":"async"` and do not
   disturb chronological expectations beyond the cursor. `evidence` records
   what was actually consulted, making the lesson auditable without reopening
   the artifact.

9. **Report back in under 50 words.** Hard budget. Four items only:
   ```text
   Lesson N · ticket #T · PR #P (~X net lines, lands in R)
   <artifact URL>
   Concept: <name>
   Ledger: through code commit B of ~TOTAL
   ```
   Everything else lives in the artifact and the ledger. Record the learner's
   self-reported score when it arrives:
   ```bash
   bash scripts/ledger.sh score django <lesson-id> <correct> 5
   ```

## Rules for teaching fidelity

- **Quote real code at the historical revision**, never the current checkout's
  version. `git show <sha>:<path>` is the only correct source.
- **Quote real discussions from the cached evidence only.** Every claim in
  §5/§7 ("the reviewer objected to…", "an alternative was proposed…") must
  cite a permalink from `evidence.sh` output. No evidence, no claim: write
  "merged without recorded debate" instead. Fabricated consensus is worse than
  an empty section.
- **The snapshot describes Django as of `WINDOW_LAST_SHA`, not HEAD.** Verify
  with `git show <last_sha>:django/__init__.py` and `git ls-tree` before
  writing. Say what is *missing* rather than hinting at what comes later.
- **Version-pin behavioural doc links** to `RELEASE=` from step 1
  (`/en/3.1/topics/async/…`), because today's stable docs may describe a
  different API than the lesson's code. Evergreen generic terms may use
  `/en/stable/` (the `ALIAS:` map does).
- Do not invent line numbers, shas, ticket numbers, PR numbers, usernames, or
  metrics. If unverified, omit the detail.
- Early-window code may be pre-async-era style; present that under Critique,
  and cite the follow-up commit from `followups.txt` that modernised it.
- Keep one artifact per lesson; revise in place by re-rendering the same id.
- Two consecutive lessons touching the same module should reference the earlier
  lesson explicitly ("we met `related_descriptors.py` in lesson 1; here it
  gained …").
- **Names and roles:** GitHub/Trac usernames are public record and fine to
  name with their role (reporter, reviewer, merger), but quote them only where
  the quote does real teaching.

## Rules for doc links

- **`ALIAS:` hrefs come from `references/django-doc-links.md`, nowhere else**;
  versioned variants are the same path with `stable` → `<X.Y>`. A plausible
  invented doc URL 404s or lands on an unrelated section, and Sphinx ignores
  unknown fragments silently.
- **`target="_blank" rel="noreferrer noopener"` is mandatory** on every
  external link, followed by `<span class="ref" aria-hidden="true">↗</span>`.
- Link the first mention per section, not every occurrence. Headings, quiz
  legends, and `<pre>` snippets stay unlinked — code must remain
  copy-pasteable. `doclinks.py inject` enforces both.
- Evidence links (Trac, GitHub, Forum) are allowed hosts listed in
  `django-doc-links.md`; Forum URLs must come from `evidence.sh forum` output,
  never guessed slugs.
- After editing the link map or template, run the maintenance gates:
  ```bash
  python3 scripts/doclinks.py test          # injection, <pre> protection, idempotence, css
  python3 scripts/doclinks.py verify-refs   # every map+template href resolves; throttled, ~3 min
  ```

## Evidence cache

`state/evidence/ticket-<N>/` and `state/evidence/forum/<query>.json` persist
across sessions. Re-rendering or auditing a lesson must read the cache, never
re-fetch (keeps quotes stable and avoids hammering three services). Refresh
only on explicit request via `evidence.sh clean`. GitHub search/REST rate
limits are the practical ceiling: one `collect` per ticket, ≤ 3 PRs per ticket
(`EV_MAX_PRS` to override).

## Status / progress output

For "where am I?", print from `ledger.sh show django`: lessons completed,
ticket range learned, tracks in progress, lifetime quiz accuracy, and what the
next window covers. No artifact. If the user asks what Django *was* at the
current point, quote the stored snapshot rather than re-deriving it from HEAD.

## Multi-repo note

The slug comes from the repo root basename (`django`), so ledgers stay separate
per checkout. `scripts/ledger.sh paths` lists all. `DJANGO_BASE` overrides the
history floor (sha, ref, or `grep:<subject-pattern>`); `DJANGO_PATHS` overrides
the source pathspec.

## Rendering traps already solved — do not reintroduce

1. **Pico restates `--pico-font-size` inside six width media queries.** A lone
   `:root` override loses to the later cascade. The canonical stylesheet from
   `doclinks.py css` re-emits every breakpoint with the scale baked in
   (20px → 15px root at 1400px). Lesson CSS uses `em`, not `rem`.
2. **A plain external link navigates the artifact window away from the
   lesson.** Hence the mandatory `target="_blank"` rule.
3. **Sphinx ignores unknown fragments** (200 + wrong landing spot), so
   `doclinks.py check` greps the page for the actual element id.
4. **`highlight_lesson.py` must run before `doclinks.py inject`** — the
   highlighter rewrites `<pre>` blocks and the injector's idempotency check
   (`class="hljs"`) depends on that order.
5. **docs.djangoproject.com rate-limits bursts (HTTP 429).** `doclinks.py`
   throttles to ~1 request/1.2s and backs off once on 429; do not remove that
   or run `check` in a tight loop.

## Git traps already solved in these scripts — do not reintroduce

1. **Never pass a pathspec to `git log -1`** — if the commit does not touch
   those paths, git silently walks back and shows an *ancestor's* diff. Take
   the full numstat once and filter by path in awk.
2. **Never combine `--diff-filter` with a pathspec on `git log`** — same
   walk-back. Read the status letter from `--name-status` in awk.
3. **`git show A..B` lists only one commit.** Use `git diff A B` for ranges.
4. **Never diff a bare sha** — it diffs against the working tree. Single-commit
   windows use `prev..sha`.
5. **Pathspec globs need quoting** and survive as single argv elements; the
   script uses a bash array (`PATHS_ARR`), with the locale exclusion applied in
   awk via `EXCLUDE_RE` because awk has no negative lookahead.
6. **History order ≠ ancestry order.** The listing is `--topo-order --reverse`;
   adjacent indices can still be non-ancestor-related. `window_breaks` checks
   each pair and `peek` exposes the verdict as `lin`. Non-linear windows
   aggregate per-commit numstats instead of a range diff.
7. **On this checkout the upstream release tags are not ancestors of HEAD**
   (the local main diverged from them at the 3.0 alpha), so `git describe
   --contains` and `git tag --contains` are useless here. Release mapping uses
   the "Finalized release notes for Django X.Y" subject markers instead
   (`window.sh release <sha>` finds the *next* marker after the commit —
   commits after "Finalized 3.0" ship in 3.1). Local shas nevertheless resolve
   against `github.com/django/django` via the API.
