---
name: year-digest
description: 'Zero-entry progress assistant for the 2027 roadmap (personal-improvement/). Derives blog posts, notes, repo activity, skills inventory, and declarative milestone evidence automatically; generates the visual board; ranks next-week WIP from scored options. Use when the user asks for a weekly review, monthly or quarterly digest, roadmap progress, "year digest", /year-digest, wants to capture a note ("note: ..."), do the Sunday reading check-in, or confirm suggested milestone closures.'
---

# year-digest (v3)

Principle: **derive, don't transcribe**. The user reads/writes/codes; this skill does the bookkeeping.
Design spec: `personal-improvement/design-assistant-v3.md`
(v2 pipeline parts superseded; `skill-spec-2027-digest.md` kept for history).

Three skills share one brain (the ledger): **year-digest** (weekly ritual),
**next-advisor** ("what next?"), **opportunity-scout** (market feedback loop).
Scripts do all deterministic work; LLM steps only interpret, narrate, and propose —
never invent state.

## Key paths
- Ledger (truth): `personal-improvement/ledger/state.yaml` (schema 3)
- Skill inventory: `ledger/skills.yaml` · Job inbox: `opportunities/`
- Scripts: `scripts/{collect,evidence,score,render_board,opportunities}.py` (+ `common.py`)
- One-shot weekly pipeline: `scripts/run-weekly.sh [--gh]`
- Cache (disposable): `ledger/cache/*.json` · Digests: `ledger/weekly/YYYY-Wnn.md`
- Generated board: `ledger/board/index.html` → artifact id `2027-roadmap-staff-evidence-year`
- Blog source: `matagus.dev/` (canonical, branch main)

## Weekly workflow (default, Sunday ~10 min)
0. If `opportunities/raw/` has unprocessed files, run **opportunity-scout** first
   (its insights feed the market pulse + career relevance below).
1. Run: `bash personal-improvement/scripts/run-weekly.sh`
   (add `--gh` when security/alert/issue evidence matters; network failures degrade
   gracefully). This runs collect → evidence → score --weekly in order.
2. Read `ledger/weekly/<week>.md` + `ledger/cache/scoreboard.json`. Fill **Narrative**
   (3–5 sentences, coach tone: data not shame). The **Next week WIP** section is
   pre-filled from `cache/options.json` top-2 build options — adjust only with reason;
   habits protected first, WIP ≤2 builds.
3. Board: `python3 scripts/render_board.py --artifact` then
   `render_artifact({ id: "2027-roadmap-staff-evidence-year" })`.
   **Never hand-edit the HTML** — it is generated from cache.
4. Present a one-screen summary. List **suggested milestone closures** with their
   evidence (every declarative check ok=true) and ask for confirmation. Only on
   explicit confirmation: set `status: done` in `state.yaml` and append evidence
   links/paths. Never auto-close. `manual` checks (ok=null) always need the human.
5. Sunday reading check-in — **infer first**: days with `kind: book` inbox notes count
   as reading evidence (`habits.reading_book_note_days` in scoreboard). Ask only for
   the remaining nights ("book notes show 4 nights — did you read any other nights?")
   → append `week,reading_days,note` to `ledger/checkins.csv`.
6. **Market pulse** (if `opportunities/insights.yaml` exists): the weekly md already
   carries a 3-line pulse (top demanded skill, biggest gap, leading flavor). In chat,
   flag milestones whose `skills:` intersect uncovered gaps — "this milestone also
   closes a market gap seen in N/M jobs".

## Monthly / quarterly (implemented, not just specced)
- Same pipeline run; then aggregate `cache/posts.json` by month/type for the
  4-posts/month cadence check (posts of any form count; auto-releases excluded).
- Quarter mode: build the exit-criteria table from `2027-roadmap.md` §4 vs milestone
  statuses in `state.yaml` (done / in_progress / pending / overdue per criterion);
  surface capacity burn from `scoreboard.capacity` and propose re-sequencing if
  overcommitted (proposals only — roadmap edits are human decisions).
- Decision reminders: matorral Mar 31, flavor Jun 30, stretch Sep 30, archive-list Q1.
  Record outcomes in `state.yaml` when the user makes them.

## Note capture (any time)
- User says "note: …" (or drops a file in inbox/): write `inbox/YYYY-MM-DD-<slug>.md`
  with frontmatter `date`, optional `tags`, `kind` (note|link|quote|book|post-seed).
  One note = one file. File verbatim; never polish or rewrite.
- User says "job: …" → file it in `opportunities/raw/` instead (see opportunity-scout).
- Processed notes move to `inbox/archive/YYYY/` only when the user asks.

## Guardrails
- Never invent progress: closures need evidence + user confirmation; suggestions are proposals.
- Never write blog content (writing-coach is a separate future skill).
- `cache/` and `ledger/board/` are regenerated output — never hand-edit;
  `state.yaml` + `skills.yaml` are the curated files (human-confirmed edits only).
- Idempotent per ISO week; re-running overwrites that week's outputs only.
- gh/network errors → advisory sections marked "stale" (ok=null), never block the digest.
- Vocabulary discipline: milestone `skills:` ids must exist in `skills.yaml`
  canonical_skills; collect.py warns on typos.