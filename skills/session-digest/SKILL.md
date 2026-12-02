---
name: session-digest
description: Summarize recent pi sessions across all projects into one concise in-chat digest, grouped by folder, with an overview per project, end-of-session goals, pending todos, PR/artifact links, resume commands, and [OPEN] flags for sessions still held by running pi/herdr panes. Use when the user asks to recap/summarize recent sessions, "what was I working on", catch up after time away, decide which open sessions to close, or invokes /session-digest [days].
---

# Session digest

Produce a short plain-English digest of recent pi sessions so the user can see
where every project stands and safely close idle panes. Read-only: never kill
processes, close panes, or modify sessions.

## Run it

One command does everything (extraction + cheap-model summaries):

```bash
python3 <skill-dir>/scripts/digest.py --days 14
```

`<skill-dir>` is this skill's directory. Defaults live in `config.json` next to
this file (window 14 days, latest 5 closed sessions per project, skip closed
sessions with <3 user messages; the cheap model is configurable via `--model`).

Map the user's request to flags:
- "last week" / "7 days" / `/session-digest 7` → `--days 7`
- "last month" → `--days 30`
- "more sessions per project" → `--max-per-project 10`
- different cheap model → `--model provider/id`
- raw evidence without LLM calls (debugging) → `--json-only`

Open sessions are always included even if trivial; `[OPEN]` means a running pi
process still holds that session (detected via herdr-core live pane titles and
process-start matching). Each open session gets a
`cd <cwd> && pi --session <id>` resume line.

## Output rules

- The script prints the final markdown digest: a title/stats line, then per
  project a `## name` heading, its path, a 1-2 sentence overview, and one bullet
  block per session (goal at end, Pending, Links, Resume-if-open).
- **Relay stdout to the user verbatim.** Do not re-summarize, expand, reorder,
  or add commentary. The cheap model already wrote it concisely.
- If stdout says no sessions were found, just say that and suggest a wider
  `--days` window.
- If stderr shows an LLM failure for a project, the script already substituted
  a raw extract; no action needed unless the user asks.

## Cost / safety

- Summaries run headless: `pi -p --no-session --no-tools --model <cheap>` from
  /tmp, one call per project, parallel. No session files are created.
- The expensive orchestrating model only runs the script and relays output.
- Nothing is written to disk except the script's own stdout; sessions, panes,
  and processes are never touched.
