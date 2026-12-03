#!/usr/bin/env bash
# evidence.sh - gather and cache the full public story behind a Django commit:
# Trac ticket, GitHub PR(s) + review discussion, follow-up commits, and
# Django Forum threads. Everything lands in a per-ticket cache dir so lessons
# never re-fetch and every quote in an artifact cites a cached source.
#
# Usage:
#   evidence.sh collect <sha> [ticket]   gather all evidence for the commit's ticket
#   evidence.sh forum <query>            search forum.djangoproject.com (cached)
#   evidence.sh show <ticket>            list cached files + discussion summary
#   evidence.sh clean <ticket>           drop the cache for one ticket
#
# Env:
#   LEARN_DJANGO_STATE   state dir (default ~/.pi/agent/skills/learn-django-from-prs/state)
#   EV_MAX_PRS           max PRs to fetch per ticket (default 3)
#
# Requires: gh (authenticated), curl, python3, and cwd inside the django repo.
# Network failures degrade gracefully: a .error file records what failed and
# collect still exits 0 with what it got.
set -euo pipefail

STATE_DIR="${LEARN_DJANGO_STATE:-$HOME/.pi/agent/skills/learn-django-from-prs/state}"
EV_MAX_PRS="${EV_MAX_PRS:-3}"
UPSTREAM="repos/django/django"

git rev-parse --show-toplevel >/dev/null 2>&1 || { echo "ERROR=run inside the django repo"; exit 2; }

cmd="${1:-help}"; shift || true
[[ "$cmd" == help ]] && { echo "usage: evidence.sh collect <sha> [ticket] | forum <query> | show <ticket> | clean <ticket>"; exit 64; }

slugify() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]' | sed -e 's/[^a-z0-9]\+/-/g' -e 's/^-*//;s/-*$//' | cut -c1-60; }

gh_json() {  # gh_json <api-path> <outfile>
  if gh api "$1" > "$2.tmp" 2>"$2.err"; then
    mv "$2.tmp" "$2"; rm -f "$2.err"
  else
    rm -f "$2.tmp"; mv "$2.err" "$2.error"
    echo "WARN=gh api $1 failed (see $2.error)"
  fi
}

case "$cmd" in
  collect)
    sha="${1:?evidence.sh collect needs a commit sha}"
    full="$(git rev-parse --verify "$sha^{commit}")" || { echo "ERROR=unknown sha: $sha"; exit 3; }
    subject="$(git log -1 --format='%s' "$full")"
    ticket="${2:-}"
    if [[ -z "$ticket" ]]; then
      ticket="$(printf '%s' "$subject" | { grep -oE 'Fixed #[0-9]+' || true; } | head -1 | { grep -oE '[0-9]+' || true; })"
      [[ -n "$ticket" ]] || ticket="$(printf '%s' "$subject" | { grep -oE '#[0-9]+' || true; } | head -1 | tr -d '#')"
    fi
    [[ -n "$ticket" ]] || { echo "ERROR=no ticket number in subject and none given: $subject"; exit 3; }

    dir="$STATE_DIR/evidence/ticket-$ticket"
    mkdir -p "$dir"
    echo "EVIDENCE_DIR=$dir"
    echo "TICKET=$ticket"
    echo "SHA=$full"

    # --- local git facts (free, offline) ---
    git log -1 --format='SUBJECT=%s%nAUTHOR=%an%nDATE=%ad%n%nBODY:%n%b' --date=short "$full" > "$dir/commit-meta.txt"
    git show --format= --stat "$full" > "$dir/commit-stat.txt"
    git log --format='%h %ad %s' --date=short --grep="#$ticket" "$full..HEAD" > "$dir/followups.txt" || true
    echo "FOLLOWUPS=$(wc -l < "$dir/followups.txt" | tr -d ' ')"

    # --- GitHub: commit -> PRs -> discussion ---
    gh_json "$UPSTREAM/commits/$full/pulls" "$dir/prs.json"
    if [[ -f "$dir/prs.json" ]]; then
      prs="$(python3 -c 'import json,sys;print(" ".join(str(p["number"]) for p in json.load(open(sys.argv[1]))[:int(sys.argv[2])]))' "$dir/prs.json" "$EV_MAX_PRS" 2>/dev/null || true)"
      echo "PRS=$prs"
      for n in $prs; do
        gh_json "$UPSTREAM/pulls/$n" "$dir/pr-$n.json"
        gh_json "$UPSTREAM/issues/$n/comments?per_page=100" "$dir/pr-$n-comments.json"
        gh_json "$UPSTREAM/pulls/$n/reviews?per_page=100" "$dir/pr-$n-reviews.json"
        gh_json "$UPSTREAM/pulls/$n/comments?per_page=100" "$dir/pr-$n-review-comments.json"
      done
    fi

    # --- Trac ticket (design discussion often lives here, not on GitHub) ---
    if curl -sfL --max-time 60 "https://code.djangoproject.com/ticket/$ticket" -o "$dir/trac-$ticket.html.tmp"; then
      mv "$dir/trac-$ticket.html.tmp" "$dir/trac-$ticket.html"
      echo "TRAC_BYTES=$(wc -c < "$dir/trac-$ticket.html" | tr -d ' ')"
    else
      rm -f "$dir/trac-$ticket.html.tmp"
      echo "WARN=trac fetch failed for ticket $ticket" > "$dir/trac-$ticket.html.error"
    fi
    echo "COLLECTED=1"
    ;;

  forum)
    query="${1:?evidence.sh forum needs a search query}"
    fdir="$STATE_DIR/evidence/forum"
    mkdir -p "$fdir"
    out="$fdir/$(slugify "$query").json"
    enc="$(python3 -c 'import sys,urllib.parse;print(urllib.parse.quote(sys.argv[1]))' "$query")"
    if curl -sfL --max-time 45 "https://forum.djangoproject.com/search.json?q=$enc" -o "$out.tmp"; then
      mv "$out.tmp" "$out"
      echo "FORUM_CACHE=$out"
      python3 - "$out" <<'EOF'
import json, sys
d = json.load(open(sys.argv[1]))
topics = d.get("topics", [])
print(f"TOPICS={len(topics)}")
for t in topics[:10]:
    print(f"  {t['id']}\t{t.get('posts_count','?')}p\t{t['title'][:80]}\thttps://forum.djangoproject.com/t/{t['slug']}/{t['id']}")
EOF
    else
      rm -f "$out.tmp"
      echo "ERROR=forum search failed for: $query"
      exit 4
    fi
    ;;

  show)
    ticket="${1:?evidence.sh show needs a ticket number}"
    ticket="${ticket#\#}"
    dir="$STATE_DIR/evidence/ticket-$ticket"
    [[ -d "$dir" ]] || { echo "ERROR=no cache for ticket $ticket; run: evidence.sh collect <sha> $ticket"; exit 3; }
    echo "EVIDENCE_DIR=$dir"
    ls -la "$dir" | tail -n +2
    [[ -f "$dir/prs.json" ]] && python3 - "$dir" <<'EOF'
import json, os, sys
d = sys.argv[1]
try:
    prs = json.load(open(os.path.join(d, "prs.json")))
except Exception:
    prs = []
for p in prs:
    n = p["number"]
    print(f"PR {n}: {p.get('title','')[:70]} state={p.get('state')} merged={bool(p.get('merged_at'))}")
    for kind, fn in [("comments", f"pr-{n}-comments.json"), ("reviews", f"pr-{n}-reviews.json"),
                     ("review-comments", f"pr-{n}-review-comments.json")]:
        path = os.path.join(d, fn)
        if os.path.exists(path):
            try:
                print(f"  {kind}: {len(json.load(open(path)))}")
            except Exception:
                print(f"  {kind}: parse error")
        elif os.path.exists(path + ".error"):
            print(f"  {kind}: FETCH FAILED")
EOF
    ;;

  clean)
    ticket="${1:?evidence.sh clean needs a ticket number}"
    rm -rf "$STATE_DIR/evidence/ticket-${ticket#\#}"
    echo "CLEANED=ticket-${ticket#\#}"
    ;;

  *) echo "usage: evidence.sh {collect <sha> [ticket]|forum <query>|show <ticket>|clean <ticket>}" >&2; exit 64 ;;
esac
