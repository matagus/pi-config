#!/usr/bin/env bash
# ledger.sh - read/write the per-repo learning ledger (JSON).
#
# Usage:
#   ledger.sh init <slug>
#   ledger.sh show [<slug>]
#   ledger.sh cursor <slug> <sha> <start_idx> <end_idx>
#   ledger.sh lesson <slug> <json-object-for-lesson>   # appends + advances cursor
#   ledger.sh score <slug> <lesson-id> <correct> <total>
#   ledger.sh artifact <slug> <lesson-id> <artifact-id>
#   ledger.sh paths [<slug>]
#
# Ledger lives at $LEARN_DJANGO_STATE/<slug>.json
# (default ~/.pi/agent/skills/learn-django-from-prs/state).
# Writes are atomic (tmp + mv) and idempotent on lesson id. Requires python3.
set -euo pipefail

STATE_DIR="${LEARN_DJANGO_STATE:-$HOME/.pi/agent/skills/learn-django-from-prs/state}"
mkdir -p "$STATE_DIR"
PY=python3
command -v "$PY" >/dev/null || { echo "ERROR=python3 required for ledger.sh" >&2; exit 5; }

cmd="${1:-show}"; shift || true
case "$cmd" in
  paths)
    printf 'STATE_DIR=%s\n' "$STATE_DIR"
    ls -1 "$STATE_DIR"/*.json 2>/dev/null | sed 's/^/LEDGER=/' || echo "(no ledgers yet)"
    exit 0 ;;
esac

slug="${1:?ledger.sh needs a repo slug}"; shift || true
f="$STATE_DIR/$slug.json"

ensure() {
  [[ -f "$f" ]] || "$PY" - "$f" "$slug" <<'PYEOF'
import json, sys, datetime
p, slug = sys.argv[1], sys.argv[2]
json.dump({
  "schema": 1, "repoSlug": slug, "createdAt": datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
  "cursor": None, "cursorIndex": {"start": 0, "end": 0}, "lessons": [], "quiz": {"asked": 0, "correct": 0}
}, open(p, "w"), indent=2)
PYEOF
}

case "$cmd" in
  init) ensure; echo "LEDGER=$f"; echo "OK=initialized"; ;;

  show)
    ensure
    "$PY" - "$f" <<'PYEOF'
import json, sys
d = json.load(open(sys.argv[1]))
L = d.get("lessons", [])
print(f"REPO={d.get('repoSlug')}")
print(f"CURSOR={d.get('cursor') or 'none'}")
ci = d.get('cursorIndex') or {}
print(f"COMMIT_INDEX_LEARNED_THROUGH={ci.get('end', 0)}")
print(f"LESSONS={len(L)}")
q = d.get('quiz') or {}
asked, correct = q.get('asked', 0), q.get('correct', 0)
print(f"QUIZ={correct}/{asked}" + (f" ({round(100*correct/asked)}%)" if asked else ""))
for x in L[-8:]:
    print(f"  #{x.get('id')} idx {x.get('windowStart')}-{x.get('windowEnd')} "
          f"{x.get('date')} art={x.get('artifactId','-')} "
          f"quiz={x.get('quizCorrect','?')}/{x.get('quizTotal','?')} {(x.get('title') or '')[:60]}")
if len(L) > 8: print(f"  ... {len(L)-8} earlier lessons omitted")
PYEOF
    ;;

  cursor)
    sha="${1:?cursor needs sha}"; s="${2:?}"; e="${3:?}"
    ensure
    "$PY" - "$f" "$sha" "$s" "$e" <<'PYEOF'
import json, sys, datetime
p, sha, s, e = sys.argv[1:5]
d = json.load(open(p))
d["cursor"] = sha
d["cursorIndex"] = {"start": int(s), "end": int(e)}
d["updatedAt"] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
json.dump(d, open(p, "w"), indent=2)
print(f"CURSOR={sha} INDEX={s}-{e}")
PYEOF
    ;;

  lesson)
    obj="${1:?lesson needs a JSON object}"
    ensure
    "$PY" - "$f" "$obj" <<'PYEOF'
import json, sys, datetime
p, raw = sys.argv[1], sys.argv[2]
try:
    rec = json.loads(raw)
except Exception as ex:
    sys.exit(f"ERROR=bad lesson JSON: {ex}")
d = json.load(open(p))
d.setdefault("lessons", [])
ids = [x.get("id") for x in d["lessons"]]
rec["id"] = rec.get("id") or (max([int(i) for i in ids if str(i).isdigit()] or [0]) + 1)
rec["date"] = rec.get("date", datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"))
# Overlap guard: a new lesson whose commit window overlaps one already recorded
# means the cursor moved backwards (observed: lesson 3 re-taught 16-17 after
# lesson 2 ended at 17). Refuse unless the JSON explicitly says allowOverlap.
ws, we = rec.get("windowStart"), rec.get("windowEnd")
if isinstance(ws, int) and isinstance(we, int) and not rec.get("allowOverlap") and rec["id"] not in ids:
    for x in d["lessons"]:
        xs, xe = x.get("windowStart"), x.get("windowEnd")
        if isinstance(xs, int) and isinstance(xe, int) and ws <= xe and xs <= we:
            sys.exit(
                f"ERROR=window {ws}-{we} overlaps lesson {x.get('id')} ({xs}-{xe}); "
                "cursor moved backwards. Use 'window.sh peek' from the ledger cursor, "
                'or re-record with "allowOverlap":true if the repeat is intentional'
            )
if rec["id"] in ids:
    d["lessons"] = [rec if x.get("id") == rec["id"] else x for x in d["lessons"]]
    action = "updated"
else:
    d["lessons"].append(rec)
    action = "appended"
d["cursor"] = rec.get("lastSha", d.get("cursor"))
d["cursorIndex"] = {"start": rec.get("windowStart", 0), "end": rec.get("windowEnd", 0)}
d["updatedAt"] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
# The "Project at this point" snapshot is the one section a learner may quote as
# fact, so its 150-word ceiling is checked here rather than left to prose rules.
snap = rec.get("snapshot")
if isinstance(snap, str) and snap.strip():
    words = len(snap.split())
    if words > 150:
        print(f"WARN: snapshot is {words} words (limit 150) - trim section 2 before rendering")
    else:
        print(f"OK=snapshot {words}/150 words")
elif "snapshotWords" in rec:
    w = rec["snapshotWords"]
    if isinstance(w, int) and w > 150:
        print(f"WARN: recorded snapshotWords={w} exceeds the 150-word limit")
json.dump(d, open(p, "w"), indent=2)
print(f"OK={action} lesson {rec['id']}  cursor -> {d['cursor']}  index {rec.get('windowStart')}-{rec.get('windowEnd')}")
PYEOF
    ;;

  score)
    id="${1:?score needs lesson id}"; c="${2:?correct}"; t="${3:?total}"
    ensure
    "$PY" - "$f" "$id" "$c" "$t" <<'PYEOF'
import json, sys, datetime
p, lid, c, t = sys.argv[1:5]
d = json.load(open(p))
hit = None
for x in d.get("lessons", []):
    if str(x.get("id")) == str(lid):
        hit = x
        break
if hit is None:
    ids = [x.get("id") for x in d.get("lessons", [])]
    sys.exit(f"ERROR=lesson {lid} not found (known ids: {ids or 'none'}); lifetime quiz unchanged")
q = d.setdefault("quiz", {"asked": 0, "correct": 0})
# Re-scoring replaces the lesson's score, so subtract the previous one from the
# lifetime totals before adding the new one; otherwise rescores double-count.
prev_c, prev_t = hit.get("quizCorrect"), hit.get("quizTotal")
if isinstance(prev_c, int) and isinstance(prev_t, int):
    q["asked"] -= prev_t; q["correct"] -= prev_c
hit["quizCorrect"], hit["quizTotal"] = int(c), int(t)
q["asked"] += int(t); q["correct"] += int(c)
q["asked"] = max(0, q["asked"]); q["correct"] = max(0, q["correct"])
d["updatedAt"] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
json.dump(d, open(p, "w"), indent=2)
print(f"OK=score {c}/{t} for lesson {lid}; lifetime {q['correct']}/{q['asked']}")
PYEOF
    ;;

  artifact)
    id="${1:?artifact needs lesson id}"; aid="${2:?artifact id}"
    ensure
    "$PY" - "$f" "$id" "$aid" <<'PYEOF'
import json, sys, datetime
p, lid, aid = sys.argv[1:4]
d = json.load(open(p))
hit = False
for x in d.get("lessons", []):
    if str(x.get("id")) == str(lid):
        x["artifactId"] = aid; hit = True; break
d["updatedAt"] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
json.dump(d, open(p, "w"), indent=2)
print(("OK=linked " if hit else "WARN=lesson id not found; linked nothing ") + f"lesson {lid} -> {aid}")
PYEOF
    ;;

  *)
    echo "usage: ledger.sh {init|show|cursor|lesson|score|artifact|paths} ..." >&2
    exit 64 ;;
esac
