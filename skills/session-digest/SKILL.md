---
name: session-digest
description: Summarize my recent pi sessions into one short digest. Use when the user asks to recap recent sessions, "what was I working on", or invokes /session-digest.
---

# Session digest (raw version)

A simple first version: list my recent sessions with their project and first
request, so I can remember what I was working on. Grouping by project,
open-session flags, resume commands and todos come later.

## Steps

1. Find session logs under `~/.pi/agent/sessions/` — one folder per project,
   each holding JSONL session files. `pi-session-finder` can help locate them.
2. Keep sessions with activity in the last 14 days.
3. For each session, read the first user message and the last activity
   timestamp from the JSONL.
4. Print a flat list, newest first: date · project folder · first request
   (trimmed to one line).

Keep it short. Do not summarize whole conversations yet — just enough to
recognize each session and jump back in.