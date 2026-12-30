---
name: opportunity-scout
description: 'Market feedback loop for the 2027 Staff-move plan (personal-improvement/). Turns job dumps in opportunities/raw/ into analyzed records with verbatim-quoted requirements, computes fit vs the skill inventory and milestones, and aggregates a demand profile (insights.yaml) that feeds priorities, gap proposals, and the staff-flavor decision. Use when the user says "analyze jobs", /opportunities, "job: ...", "what does the market want?", asks for staff-flavor decision support, or when raw/ has new files during the weekly digest.'
---

# opportunity-scout

The career feedback loop of assistant v3. Scripts do the deterministic half
(`scripts/opportunities.py`); the LLM only **extracts with quotes, tags, and phrases
proposals** — it never invents requirements and never applies state changes.

Design spec: `personal-improvement/design-assistant-v3.md` §5.3.

## Key paths
- Job inbox: `opportunities/raw/` (capture rules: `opportunities/README.md`)
- Analyzed records (durable corpus): `opportunities/analyzed/<id>.yaml`
- Archive (move, never delete): `opportunities/archive/`
- Demand profile (regenerable): `opportunities/insights.yaml`
- Vocabulary + proof-of-work: `ledger/skills.yaml` · Plan: `ledger/state.yaml`
- Script: `scripts/opportunities.py {scaffold,fit,validate,aggregate}`
- Repo root: `personal-improvement/`

## Capture ("job: …" any time)
File the dump **verbatim** into `opportunities/raw/YYYY-MM-DD-<slug>.md` with optional
frontmatter (date, source: linkedin|hn|recruiter-email|referral|other, url, company).
No organizing at capture time. Presence in raw/ = relevant; **no hard filters**.

## Pipeline
1. `python3 scripts/opportunities.py scaffold` — one analyzed YAML skeleton per
   unprocessed raw file (id assigned, frontmatter parsed). URL-only dumps with no
   fetched text are marked `unfetched`.
2. **LLM extraction per record** (edit the analyzed YAML):
   - `requirements`: canonical skill ids from `skills.yaml` + weight (must|nice) +
     **verbatim quote** from the JD. If a needed skill id doesn't exist, PROPOSE the
     addition (with aliases/category) — do not silently extend the vocabulary.
   - `role_title`, `level` (senior|staff|principal|founding|unknown), `flavor`
     (matches staff-flavor decision options: ai-infra-agent-platform |
     backend-platform-python | rust-systems-tooling | other), `remote`, `comp_signal`
     (verbatim if stated, else null), `signals` (what makes it Staff-level: scope,
     influence, ambiguity), suggested `interest` (human decides).
   - Set `analyzed:` date. URL-only + unfetchable → keep `unfetched: true`, ask the
     user to paste the text. **Never guess requirements.**
3. `python3 scripts/opportunities.py validate --all` — vocabulary + verbatim-quote
   guardrails must pass (quotes must appear in raw_text). Fix extraction, not the guard.
4. `python3 scripts/opportunities.py fit --all` then `aggregate` → insights.yaml
   (+ history snapshot in cache/demand-history.json for trends).
5. **Report:** N analyzed, top demand shifts (trend column), new gaps, flavor
   scoreboard, watchlist (high-interest open roles, relevance-ordered). Propose
   (never apply): canonical-skill additions, gap_actions phrasing, milestone skill
   tags, interest levels. Human accepts → edits land in skills.yaml / state.yaml.
6. Archive expired/rejected records **on request**: move the analyzed YAML to
   `archive/` and set status; never delete anything.

## Cadence
On-demand + piggyback on the weekly digest when `raw/` has unprocessed files
(year-digest step 0). No cron daemon — the Sunday ritual is the scheduler.

## Decision support (staff-flavor, due Jun 30)
When asked, produce a one-page comparison from `insights.yaml flavor_signals`
(counts, avg relevance, coverage join) + traction evidence from the scoreboard.
The decision itself is human-owned: record the outcome in `state.yaml decisions`.

## Guardrails
- Never fabricate requirements: every requirement carries a verbatim quote;
  unfetched URLs are excluded from demand math.
- Relevance/fit are computed deterministically by the script; the LLM only extracts
  and phrases. Low-fit records still count toward demand (they're market signal).
- Proposals vs state: scout proposes; only human-confirmed edits touch
  skills.yaml / state.yaml.
- Privacy: recruiter names/comp stay in this private repo; sanitize-before-publish
  for anything derived from it.