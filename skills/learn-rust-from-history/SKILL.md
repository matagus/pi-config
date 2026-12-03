---
name: learn-rust-from-history
description: Learn Rust by working through a real repository's git history in ordered lessons. Sizes each lesson by reading per-commit churn metrics rather than a fixed commit count, then generates an interactive HTML/CSS artifact with a narrative of what changed, a plain-English under-150-word snapshot of what the project is and how it works at that commit, a Mermaid module map, annotated exemplar snippets, one idiom deep-dive, a critique section, and a CSS-only self-check quiz (up to 5 questions), cross-linked to the official Rust Reference, book, and std docs (doc.rust-lang.org) so named concepts are clickable, recorded in a per-repo ledger so the next invocation resumes at the last commit studied. Use when the user asks to learn/study/practice Rust from this repo, continue their Rust lesson, review commits as a tutorial, resume where they left off, jump to a commit range, ask what the project does at this point, or add doc links to an existing lesson artifact.
---

# Rust History lessons

Teach Rust from the evolution of the repository the user is standing in. Each
invocation produces **one lesson** covering a window of commits that touched
source code, rendered as a portable artifact, and recorded in a durable ledger.

Read `references/rust-idioms.md` and `references/lesson-template.md` before
generating a lesson. Both live next to this file.

## Commands the user means

| User says | Do |
|---|---|
| `/skill:learn-rust-from-history` , "next lesson", "continue" | Lesson starting at the ledger cursor (`next`) |
| `next 25` / "bigger window" | Same, but raise the line budget for a longer lesson |
| "lesson 7" / "revisit lesson 7" | Show that lesson's artifact; re-render if files moved |
| "jump to <sha>" / "start from v0.5" | `jump` mode from that commit |
| "goto commit 40" / "index 40" | `at` mode on the absolute code-commit index |
| "where am I?" / "progress" | `status` only, no artifact |
| "what does the project do at this point?" | Print section 2 of the latest lesson verbatim; no new artifact |
| "reset" | Clear cursor, keep lesson history |
| "list lessons" | Ledger summary table |
| "add links to lesson N" / "linkify lesson N" | Run the doc-link pass on an existing artifact (see "Re-linking an old lesson") |

## Sizing a lesson: you decide, not the number 10

A fixed commit count is wrong because commits are not uniform. In rtk, code
commit 1 adds 1,142 lines while commit 10 adds 15 — ten commits spans everything
from a whole architecture to a two-line flag tweak. **Read the churn data first,
then choose where the lesson ends.**

Budget targets (tune per repo after the first lesson):

| Signal | Interpretation |
|---|---|
| cumulative `net` ≈ 400–700 | Comfortable single lesson. Stop here. |
| `net` > 900 in one commit | That commit alone is a lesson. Do not add more. |
| several consecutive commits with `net` < 30 | Bundle them into one thematic lesson, or skip ahead. |
| `newmod` > 0 | A new module is a natural lesson boundary / opening topic. |
| `cargo=Y` | Dependency-graph change — worth its own critique angle. |
| `merge=1` with `files=0` | Empty merge commit. Never end a lesson on it; absorb or skip. |
| Hard ceiling | 15 commits, even if under budget. Split larger themes. |

Also honour **thematic closure**: a lesson should end when a story is complete
("kubectl output is now fully compacted"), not merely when bytes ran out. When
the budget and the theme disagree, prefer the theme and say why in the lesson.
A third check is available since section 2 exists: **is the project describable
in one plain-English paragraph at this commit?** A window that ends mid-migration
("half the commands route through the new runner, half do not") produces a
snapshot nobody can learn from — prefer to close the migration.

State the decision explicitly to the user before generating:
`"commits 11–13 (~820 net lines): wget + SQLite tracking; commit 12 alone is a
lesson-sized change, so I'm stopping at 13."`

## Procedure for a new lesson (`next`)

1. **Get the churn data and pick the window.** From the repo root:

   ```bash
   bash scripts/window.sh status     # facts + current cursor
   bash scripts/window.sh peek       # ~25 commits of churn, starting at cursor+1
   ```

   Resolve `scripts/` relative to this skill's directory. `peek` prints one row
   per code commit: `idx sha8 files plus minus net newmod cargo merge lin subject`.
   Apply the budget table above and choose `end_idx`.

   **Read `lin` before choosing where to stop.** History order is not ancestry
   order: on any repo with merged feature branches, a commit can be listed after
   its own descendants. `lin=0` marks exactly that — the previous code commit is
   *not* this commit's ancestor. A window spanning such a point cannot be
   described by one `first^..last` diff, and git will not warn you: it silently
   diffs from a merge base instead. Observed in rtk, where that artefact reported
   `pnpm_cmd.rs +308` for a vitest-only window. `window.sh` detects the case and
   prints `WINDOW_LINEAR=0` + `WINDOW_BREAKS=18>19` +
   `DIFF_MODE=per-commit-aggregate`. Prefer to end a lesson at the last `lin=1`
   commit; if the theme genuinely spans the break, say so in the narrative and
   trust the aggregated file list, never `RANGE`.

   Then materialise that exact window:

   ```bash
   bash scripts/window.sh at <start_idx>   # or: first N | jump <ref> N
   ```

   which returns `RANGE`, `WINDOW_FIRST_SHA`, `WINDOW_LAST_SHA`,
   `WINDOW_LINEAR`, `DIFF_MODE`, largest-changed files, and deps at window end.
   `peek` defaults to the ledger cursor; pass explicit `start`/`N` to look
   further (`peek 40 30`). For a non-linear window read code with `git show
   <sha>:<path>` and per-commit numstats rather than a range diff.

   If `REACHED_END=1`, tell the user they finished the history and offer `jump`.
   Filtering defaults to `src/*.rs` + `Cargo.toml`; set `RH_PATHS` for other
   languages (e.g. `RH_PATHS="lib/*.rs src/*.rs"`).

2. **Read the actual code.** This is the part that determines lesson quality —
   do not skip it or work from commit messages alone. For each significant file
   in the window:

   ```bash
   git show <last_sha>:<path>            # full file as it stood at window end
   git diff <RANGE> -- <path>            # what this window did to it
   git log --oneline <first_sha>..HEAD -- <path>   # later fixes (for Critique)
   ```

   Pick 3–5 snippets that are *exemplary or instructively bad*. Copy them
   verbatim; record `path:line @ sha` for each. Prefer snippets that expose
   ownership, error handling, iterators, traits, or std API choices.

3. **Write the project snapshot.** Before choosing the idiom, answer in plain
   English what the project *is* at `WINDOW_LAST_SHA`: what it does, roughly how
   it works, and what it still lacks. Read the state as of that commit —
   `git show <last_sha>:README.md`, `git ls-tree -r --name-only <last_sha>`,
   `git show <last_sha>:src/main.rs` — never from HEAD, and never paraphrase the
   current README, which describes features lessons away. Under 150 words,
   counted; prose only, no links, no table, no diagram. This becomes section 2.

4. **Choose the idiom.** Name exactly one from `references/rust-idioms.md`,
   tier-appropriate to where in the history you are (early commits → Tier 1).
   Reuse a name only when deliberately building on a prior lesson.

5. **Author the artifact.** Follow `references/lesson-template.md` precisely:
   `scaffold_artifact({ type: "html", title })`, then `python3
   scripts/doclinks.py css <bundle>/index.html` to write the canonical stylesheet
   (it carries the reduced type scale — never hand-write that `<style>` block).
   Write the rest of `index.html` as a **fragment** (no `<!doctype>`/`<html>`/
   `<body>` — a full document is served verbatim and loses Pico CSS, Mermaid, and
   the hljs runtime), hand-linking doc references from `rust-doc-links.md` as you
   go. Then run, in this order:

   ```bash
   python3 scripts/highlight_lesson.py <bundle>/index.html   # syntax colouring
   python3 scripts/doclinks.py inject  <bundle>/index.html   # generic terms you missed
   python3 scripts/doclinks.py check   <bundle>/index.html   # hrefs + fragments resolve
   python3 scripts/doclinks.py audit   <bundle>/index.html   # density, malformed links
   ```

   `check` and `audit` are render gates: both must exit 0 before you call
   `render_artifact({ id })`. Seven sections in order: story, project at this
   point, module map, code close-read, idiom deep-dive, critique, quiz. Fix every
   `details.errors` and
   every `csp/*` warning (authored JS does not run in the viewer). Quiz is
   CSS-only `<details>` + radio reveal, up to 5 questions, answer key visible in
   the same page.

6. **Commit the lesson to the ledger.**

   ```bash
   bash scripts/ledger.sh lesson <slug> '{"windowStart":A,"windowEnd":B,
     "firstSha":"...","lastSha":"...","title":"...","idiom":"...",
     "artifactId":"...","modules":["git.rs","runner.rs"],"quizTotal":5,
     "snapshotWords":87,
     "churn":{"netLines":820,"commits":3},
     "sizeRationale":"wget + SQLite tracking; commit 12 alone is lesson-sized",
     "windowLinear":true,"docLinks":23}'
   ```

   `lesson` advances the cursor to `lastSha` automatically. It **rejects a new
   lesson whose commit window overlaps an already-recorded one** (the cursor
   moved backwards); if a deliberate repeat is wanted, add `"allowOverlap":true`
   to the lesson JSON. Updating an existing lesson `id` in place is always
   allowed. Linking the artifact
   id keeps `/viewer` and the ledger consistent. Recording `sizeRationale` lets a
   later lesson (or the user) audit why the window ended where it did.
   `snapshotWords` is the count of section 2's prose (excluding the `<p class=
   "prov">` sourcing line); it must be under 150, and recording it makes the
   ceiling auditable without reopening the artifact.
   `windowLinear` is `WINDOW_LINEAR` from step 1 (`false` means the window spans a
   side branch and its numbers come from per-commit aggregation), and `docLinks`
   is the distinct-href count printed by `doclinks.py check` — together they make
   the ledger auditable without reopening the artifact.

7. **Report back in under 50 words.** Hard budget, not a style preference —
   count the words before sending. Four items only, as short lines, no sentences
   about content:

   ```text
   Lesson N · commits A–B (~X net lines)
   <artifact URL>
   Idiom: <name>
   Ledger: through code commit B of ~TOTAL
   ```

   Nothing else belongs in the reply: the window summary, the size rationale, the
   link count, and the quiz instructions all live in the artifact and the ledger.
   Stop there and let the learner read. Record their self-reported score when it
   arrives:

   ```bash
   bash scripts/ledger.sh score <slug> <lesson-id> <correct> 5
   ```

## Rules for teaching fidelity

- **Quote real code at the historical revision**, never the current checkout's
  version of the same file. `git show <sha>:<path>` is the only correct source.
- Early project code is usually **not** idiomatic. That is the lesson, not a
  defect: present `unwrap()` chains, `&String` params, and per-call regex builds
  under Critique, and cite the later commit that cleaned them up when one exists.
- Do not invent line numbers, shas, or metrics. If unverified, omit the detail.
- Teach only constructs that existed at that point in history. If the window ends
  before `anyhow` arrived, do not explain `?`-with-`anyhow` as "what this code does".
- Keep one artifact per lesson; revise in place by re-rendering the same id.
- **The "Project at this point" snapshot describes the repo as of `WINDOW_LAST_SHA`,
  not as of HEAD.** It is the one section a reader may take as fact without
  reading code, so an anachronism there is the most damaging mistake a lesson can
  contain: do not mention a module, dependency, or command that did not exist at
  that commit. Verify with `git ls-tree -r --name-only <last_sha>` before writing.
  Say what is *missing* rather than hinting at what comes later.
- Two consecutive windows touching the same module should reference the earlier
  lesson explicitly ("we met `runner.rs` in lesson 1; here it gained ...").

## Rules for doc links

- **Hrefs come from `references/rust-doc-links.md`, nowhere else.** A plausible
  invented doc URL is worse than no link: it 404s or lands the learner on an
  unrelated chapter, and they cannot tell which.
- **`target="_blank" rel="noreferrer noopener"` is mandatory** on every external
  link. The viewer shows one artifact per window, so a plain link replaces the
  lesson and the reader loses their place. Verified headlessly: `_blank` keeps
  the lesson loaded and opens the doc beside it.
- Follow each anchor with `<span class="ref" aria-hidden="true">↗</span>`; the
  canonical stylesheet styles that affordance and nothing does if you omit it.
- Link the first mention per section, not every occurrence. Headings, quiz
  legends, and `<pre>` snippets stay unlinked — labels teach nothing and code must
  remain copy-pasteable. `doclinks.py inject` enforces both of these.
- Prefer the page that *defines* the thing: Reference for language semantics,
  `std/` for an API surface, book for the narrative. When a term has a real
  fragment (`#method.from_utf8_lossy`), use it — `doclinks.py check` verifies the
  fragment exists, because rustdoc ignores unknown fragments silently.
- Teach history-faithfully even when linking. `/stable/` documents today's Rust;
  if the 2021-era code predates `LazyLock`, link the current page but say in the
  prose that this is where the language landed, not what the commit could use.

## Re-linking an old lesson

Only on explicit request — older artifacts are deliberately left as they were,
including their larger type. To bring one up to the current link standard without
touching anything else:

```bash
python3 scripts/doclinks.py inject <bundle>/index.html   # generic terms
python3 scripts/doclinks.py check  <bundle>/index.html   # gate
python3 scripts/doclinks.py audit  <bundle>/index.html   # density
render_artifact({ id })                                  # same id, in place
```

Do **not** run `doclinks.py css` on an old lesson unless the user also asked for
the smaller type: that block replaces the whole stylesheet and restyles quiz
spacing along with it.

## Status / progress output

For "where am I?", print from `ledger.sh show <slug>`: lessons completed, code
commits learned through, lifetime quiz accuracy, and what the next window covers.
No artifact. If the user instead asks what the project *is* at the current point,
quote the stored snapshot rather than re-deriving it from HEAD.

## Multi-repo note

The slug comes from the repo root basename, so ledgers stay separate per
checkout. `scripts/ledger.sh paths` lists all. To study a different language's
codebase, set `RH_PATHS` accordingly and keep everything else identical.

## Rendering traps already solved — do not reintroduce them

1. **Pico restates `--pico-font-size` inside six width media queries.** A lone
   `:root { --pico-font-size: … }` override loses to whichever block comes later
   in the cascade, so it silently does nothing at desktop widths. The canonical
   stylesheet from `doclinks.py css` re-emits every breakpoint with the scale
   baked in; measured effect is 20px → 15px root font at a 1400px viewport.
   Hand-written lesson CSS uses `em`, not `rem`, so quiz padding and borders
   shrink with the text instead of fighting it.
2. **A plain external link navigates the artifact window away from the lesson.**
   Hence the mandatory `target="_blank"` rule above.
3. **rustdoc ignores unknown fragments.** `curl -w %{http_code}` returns 200 for
   `/stable/reference/patterns.html#anything`. `doclinks.py check` greps the page
   for the actual element id, which is how several plausible-looking URLs in this
   skill were caught as 404s or dead anchors during authoring.
4. **`highlight_lesson.py` must run before `doclinks.py inject`.** Injectors that
   rewrite `<pre>` boundaries would otherwise desync the highlighter's idempotency
   check (`class="hljs"` detection) and double-process blocks.

Two maintenance gates, run after editing `doclinks.py`, the link map, or the
template:

```bash
python3 scripts/doclinks.py test          # injection, <pre> protection, idempotence,
                                          # anchor shape, stylesheet integrity
python3 scripts/doclinks.py verify-refs   # every href in the map AND in the template
                                          # resolves (page + fragment); ~2 min
```

`verify-refs` exists because doc URLs rot silently: rustdoc ignores unknown
fragments, and a 404 only surfaces when a learner clicks. It also fails if the
template demonstrates an href that the map does not vouch for.

## Git traps already solved in these scripts — do not reintroduce them

Verified empirically against rtk history:

1. **Never pass a pathspec to `git log -1`.** If the commit does not touch those
   paths, git silently walks back and shows an *ancestor's* diff. Observed:
   `git log -1 --numstat fc1ed38f -- Cargo.toml` returned commit `1b762318`'s
   change. Take the full commit diff once (`git log -1 --format= --numstat <sha>`)
   and filter by path in awk instead.
2. **Never combine `--diff-filter` with a pathspec on `git log`.** Same walk-back;
   three unrelated commits all reported `A src/config.rs A src/gain.rs A
   src/tracking.rs`. Read the `A`/`M`/`D` status letter in awk.
3. **`git show A..B` lists only one commit**, not a range. Use `git diff A B` for
   ranges and `git log -1 <sha>` for a single commit.
4. **The first commit has no parent**, so `<sha>^..<sha2>` is a fatal bad
   revision. `window.sh` detects this and emits `RANGE_KIND=root-inclusive` with
   a two-dot range.
5. **Pathspec globbing needs quoting.** `'src/*.rs'` must survive as one argv
   element; unquoted expansion through `eval` silently degrades results. The
   script uses a bash array (`PATHS_ARR`).
6. Filtering commits by walking every commit's file list costs ~35s on a 2,700-commit
   repo. Pathspec filtering on `git log` alone is ~0.1s — hence `peek` computes
   churn only for the small window actually being considered.
7. **Never diff a bare sha.** `git diff <sha>` (one revision) diffs against the
   *working tree*. On a mature checkout that reports every file added since that
   commit: `window.sh at 18` in rtk showed `src/discover/registry.rs +9003` for a
   one-commit window. Single-commit windows now use `prev..sha`, and the root
   commit uses the empty-tree object as its baseline (`RANGE_KIND=single-root`).
8. **History order ≠ ancestry order.** The listing is built with
   `--topo-order --reverse`, which fixes ordering *within* the first-parent chain
   but cannot make side-branch commits linear. Adjacent indices can still be
   non-ancestor-related (16 such pairs in rtk's first 200 code commits), so
   `window_breaks` checks each pair and `peek` exposes the verdict as `lin`. A
   non-linear window aggregates per-commit numstats instead of a range diff.
