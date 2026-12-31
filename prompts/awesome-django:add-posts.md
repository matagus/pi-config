---
description: Add Django article URLs to awesome-django-articles README following repo conventions
argument-hint: "<url> [url...]"
---

Add the following article(s) to the **awesome-django-articles** list, matching every existing
convention in the repo. Do not invent your own style.

URLs to add:

$@

---

## 0. Locate the repo

Work in the `awesome-django-articles` checkout (the one whose `README.md` starts with
`# awesome-django-articles` and an `[![Awesome](https://awesome.re/badge.svg)]` badge). If the
current directory is not that repo, stop and ask for its path — never edit an unrelated README.

## 1. Read the current state first

Before touching anything:

- `python3 ~/.pi/agent/scripts/add_posts.py sections` → the authoritative section map:
  heading lines, body ranges, entry counts, legacy-order flags, and the TOC range.
- Read the body of each section you plan to write to, by line range
  (`sed -n 'START,ENDp' README.md` from the map), plus the TOC block. Never read the whole
  README — it is ~24k chars and a full read can be blocked by the size limit.

Never rely on a remembered or hardcoded section list; the file evolves.

## 2. Verify each link (mandatory — this is the repo's PR checklist)

For every URL:

1. **It must resolve to live content.** Fetch it (`fetch_content`). Caktus Group and some other
   blogs 404 naive fetchers while the page is perfectly live — if a fetch fails, fall back to
   `web_search` before concluding a link is dead.
2. **The link text must be the article's exact published title.** Not a paraphrase, not a
   shortened form. `Django and PostgreSQL` ≠ `Django + PostgreSQL`.
3. **Find the credited author(s).** Use the page byline, not the domain owner or the publishing
   organisation, unless the organisation genuinely is the credited author.

If a URL is truly dead, or you cannot establish the real title, **skip it and report why** —
do not guess.

When pulling the title or byline out of a fetched page with `get_search_content`, pass
`findText` as an array of strings (e.g. `["by"]`), never as a JSON-encoded string.

## 3. De-duplicate

- `python3 ~/.pi/agent/scripts/add_posts.py dupes <url> [url...]` checks every URL against
  the whole README, normalising scheme, `www.`, trailing slash and query params. It prints
  `DUP` (with the matching line) or `NEW` per URL.
- Also grep the article **title**, in case it is already listed under a different URL:
  `grep -in '<title fragment>' README.md`.

If a URL or title is already present, skip it and say so.

## 4. Choose the section

Pick the single best-fitting existing section. Current sections (verify against step 1):

About Django · API Development · Architecture · Authentication & Permissions · Background Tasks ·
Django Admin · Django ORM / Database · Caching · Contributing · Debugging · Dependency Management ·
Deployment · Encryption · File Uploads · Frontend Integration · HTMX · Job Hunting ·
Learning Django · Logging · Models · Multitenancy · Performance / Scaling · Profiling ·
Request / Response · Security · Serverless · Settings · Signals · Single-File Django Projects ·
Testing · Time Zones · Type Hints · Views · Websockets

Rules:

- **Do not create a new section** unless nothing existing fits at all. If you must, add the
  heading to the body *and* to the Table of Contents, alphabetically in the TOC, and say so
  explicitly in your report and in the commit body.
- **Never reorder or rename existing sections.** Body order is mostly alphabetical but has legacy
  exceptions (e.g. `Django Admin` and `Django ORM / Database` sit before `Caching`). Preserve it.
- **Never touch the `Sources` section** unless the user hands you a newsletter / aggregator /
  feed to add there, in which case use
  ` - [Name](https://…/?utm_source=awesome-django-articles)`.

## 5. Insert the entry

Pick the position yourself: read the section and choose the line where the entry belongs
**alphabetically by title**, case-insensitive, ignoring a leading `A`/`An`/`The`. Leave legacy
unsorted entries alone. Then insert byte-exactly with the script — never hand-edit entry lines
or rewrite a whole block:

```
python3 ~/.pi/agent/scripts/add_posts.py insert \
  --section '<Section>' --title '<exact title>' --url '<url>' [--author '<Author>'] \
  --before-line <N>        # or --after-line <N>
```

The script builds the canonical line ` - [<title>](<url>) by <Author>` (one leading space),
refuses Sources / unknown sections / duplicate URLs, preserves every other byte (curly quotes,
dashes, diacritics, series markers), and prints the inserted line plus its neighbors. Omit the
position only to let it compute the alphabetical slot — then check the printed neighbors and
any SORT-WARN.

Byline rules (pass the finished string to `--author`):

- Single author → `Jane Doe`
- Two authors → `Jane Doe & John Smith` (literal ` & `, as in existing entries)
- Three or more → `A, B & C`
- No individually credited author (e.g. a company or newsletter post) → **omit `--author`**.
  Never substitute the publisher name.
- Preserve non-ASCII names and diacritics exactly (`Anže Pečar`, `Henryk Plötz`, `J.V. Zammit`).

Multi-part series keep their superscript markers in the title (`Database generated columns⁽²⁾: …`);
match the siblings. Blank-line spacing, trailing whitespace and the single final newline are
enforced by `check` in step 6 — do not "normalise" existing typography.

## 6. Keep the diff minimal — verify before committing

Run the repo's hooks if available:

```
pre-commit run --files README.md
```

Hooks in this repo: `end-of-file-fixer`, `trailing-whitespace`
(`--markdown-linebreak-ext=md`), and `codespell --write-changes`. codespell rewrites words in
place — re-read `git diff` afterwards and reject any change it made to an article title, author
name or URL. Existing entries contain real typos from the past; do not "fix" them.

Then verify the diff is pure additions:

```
python3 ~/.pi/agent/scripts/add_posts.py check
```

`check` FAILs if any pre-existing line was removed or modified, if an added line is not an
entry/TOC/heading, if trailing whitespace was introduced, or if the file does not end with a
single newline. It warns (does not fail) on out-of-order added entries — read the warnings and
fix the position with a fresh `insert` if needed. Fix everything before committing, not in a
follow-up commit.

## 7. Commit

Follow the existing message style (`git log --oneline -20` to re-check). Imperative subject,
no trailing period, no scope prefix, no Conventional Commits.

- One article → `Add "<exact title>" by <Author>`
  or `Add <short descriptive title> by <Author>`
- Several articles → `Add <N> articles about <topic>` /
  `Added <N> more articles via <source>` with a body listing each one, e.g.
  `- <Section>: <title> by <Author>` or a numbered list with `→ <Section>`
- Grouped by one author → `Add <N> articles by <Author> (<blog name>)`
- New section → mention it in the body, including where it was placed alphabetically
  (e.g. `in a new Type Hints section, placed alphabetically between Time Zones and Views`)
- Skipped or ambiguous entries → explain in the body (e.g. `the article didn't clearly credit an
  individual author on the page, so I left it without a byline`)

**Do not push.** Commit locally and let the user push. Never amend or rebase a commit that is
already on `origin` — add a follow-up commit instead.

After committing, verify **once**:

```
python3 ~/.pi/agent/scripts/add_posts.py verify
```

It prints `git show --stat HEAD` and `git status`, and FAILs if README has uncommitted changes
or HEAD skips README. If it PASSes, report and stop. Do not re-run `git diff`, `pre-commit`,
`check` or `verify` after the commit. If a tool call is blocked as a repeating loop, do not
retry it or a near-variant — stop and report.

## 8. Report back

A compact table: `URL → section → title → author(s) → added / skipped (reason)`, then the commit
hash and subject. Flag every judgement call: skipped duplicates, dead links, missing bylines,
near-miss sections, and anything codespell altered.
