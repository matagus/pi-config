#!/usr/bin/env bash
# window.sh - resolve a Django-learning commit window from git history.
#
# History is bounded below by BASE (default: the 'Finalized release notes for
# Django 3.0' commit on HEAD), so lessons only ever cover Django >= 3.0.
#
# Usage:
#   window.sh first [N]              first N code commits after BASE (default 10)
#   window.sh after <cursor-sha> [N] next N code commits after cursor
#   window.sh at <N>                 the Nth code commit (1-based, BASE-relative)
#   window.sh jump <sha-or-ref> [N]  N code commits starting at that commit
#   window.sh ticket <N>             locate the code commits fixing Trac ticket #N
#   window.sh release <sha>          which Django release a commit first landed in
#   window.sh status                 repo facts + base + ledger cursor
#   window.sh list [N]               print first N code commits with index
#   window.sh peek [start] [N]       per-commit churn to size a lesson window
#   window.sh invalidate             drop cached commit listing (after new commits land)
#
# Env:
#   DJANGO_PATHS    pathspecs for source (default: 'django/*' minus django/conf/locale)
#   DJANGO_BASE     sha/ref/grep for the history floor (default: 3.0 final release)
#   RH_LIMIT        default window size (default 10)
#   LEDGER          override ledger path
#
# Output: KEY=VAL lines, then ---TABLE--- / ---FILES--- sections. Metadata only;
# the model reads actual code with git show. Never prints whole files.
set -euo pipefail

RH_LIMIT="${RH_LIMIT:-10}"
# Pathspec array: django/* is the framework source tree; the exclude keeps
# translation catalogs (.po files under django/conf/locale) out of every churn
# number and diff — they dominate line counts and teach nothing.
if [[ -n "${DJANGO_PATHS:-}" ]]; then
  read -r -a PATHS_ARR <<< "$DJANGO_PATHS"
else
  PATHS_ARR=('django/*' ':(exclude)django/conf/locale/*')
fi
RH_PATHS_DISPLAY="${PATHS_ARR[*]}"
EXCLUDE_RE="${DJANGO_EXCLUDE:-^django/conf/locale/}"

# One canonical path filter, derived from PATHS_ARR, used by every awk below.
# git pathspec '*' matches '/', so each glob becomes ^glob$ with '.' escaped
# and '*' -> '.*'; the ':(exclude)...' magic pathspec is handled by EXCLUDE_RE
# in awk instead (awk has no negative lookahead).
pathspec_regex() {
  local p re=""
  for p in "${PATHS_ARR[@]}"; do
    [[ "$p" == ":"* ]] && continue
    p="${p//./\\.}"; p="${p//\*/.*}"
    re+="^${p}$|"
  done
  printf '%s' "${re%|}"
}
TRACK_RE="$(pathspec_regex)"

git rev-parse --show-toplevel >/dev/null 2>&1 || { echo "ERROR=not a git repo (cwd: $PWD)"; exit 2; }

ROOT="$(git rev-parse --show-toplevel)"
SLUG="$(basename "$ROOT" | tr '[:upper:]' '[:lower:]' | sed -e 's/[^a-z0-9_-]//g' -e 's/^[-_]*//' -e 's/[-_]*$//')"
[[ -n "$SLUG" ]] || SLUG="repo"
TOTAL_ALL="$(git rev-list --count HEAD)"
HEAD_SHA="$(git rev-parse HEAD)"

# History floor. On this checkout the upstream release tags are NOT ancestors of
# HEAD (rewritten main), so resolve the base by commit subject instead of tag:
# the 'Finalized release notes for Django 3.0' commit marks the 3.0 release on
# main. DJANGO_BASE overrides with any rev-parse-able ref or a grep pattern
# prefixed 'grep:'.
resolve_base() {
  local spec="${DJANGO_BASE:-grep:^Finalized release notes for Django 3\\.0}"
  if [[ "$spec" == grep:* ]]; then
    git log --format='%H' --grep="${spec#grep:}" -1 HEAD
  else
    git rev-parse --verify "$spec^{commit}"
  fi
}
BASE_SHA="$(resolve_base || true)"
[[ -n "$BASE_SHA" ]] || { echo "ERROR=could not resolve history base (DJANGO_BASE=$DJANGO_BASE)"; exit 3; }
BASE_SUBJECT="$(git log -1 --format='%s' "$BASE_SHA")"

STATE_DIR="${LEARN_DJANGO_STATE:-$HOME/.pi/agent/skills/learn-django-from-prs/state}"
LEDGER="${LEDGER:-$STATE_DIR/$SLUG.json}"
CACHE_DIR="${TMPDIR:-/tmp}/learn-django-from-prs"
mkdir -p "$CACHE_DIR"
LIST="$CACHE_DIR/$SLUG.$HEAD_SHA.$(git rev-parse --short "$BASE_SHA").codecommits.tsv"

mode="${1:-status}"

if [[ "$mode" == invalidate ]]; then
  rm -f "$CACHE_DIR/$SLUG".*.codecommits.tsv
  echo "INVALIDATED=$SLUG"
  exit 0
fi

if [[ "$mode" == release ]]; then
  # Which Django release did this commit first land in? The NEXT ancestor-line
  # marker that finalizes release notes after it (commits after 'Finalized 3.0'
  # ship in 3.1). Works on this rewritten history where `git tag --contains`
  # and `git describe --contains` do not (upstream tags are not ancestors).
  sha="${2:?window.sh release needs a sha}"
  marker="$(git rev-list --reverse --grep='^Finalized release notes for Django [0-9]' "$sha..HEAD" | head -1 || true)"
  if [[ -z "$marker" ]]; then
    echo "RELEASE=unreleased-main"
    echo "RELEASE_MARKER_SUBJECT=(no later finalization; commit is on main past the last release)"
  else
    rel="$(git log -1 --format='%s' "$marker")"
    if [[ "$rel" =~ Finalized\ release\ notes\ for\ Django\ ([0-9]+\.[0-9]+) ]]; then
      echo "RELEASE=${BASH_REMATCH[1]}"
    else
      echo "RELEASE=unknown"
    fi
    echo "RELEASE_MARKER_SUBJECT=$rel"
  fi
  exit 0
fi

# Build the filtered commit list once per HEAD, in TOPOLOGICAL order.
#
# Order matters more than it looks. `git log` defaults to reverse *commit-date*
# order, and on a repository with feature branches merged later than their
# commits were authored, date order and ancestry order disagree. That breaks the
# two things window.sh does with consecutive indices:
#
#   1. `first^..last` over a date-ordered pair is not "the work in between":
#      when commit A is dated before B but descends from it, `B^..A` reaches
#      back through an unrelated branch and reports the wrong files.
#   2. `git diff A B` on a non-ancestor pair silently walks merge bases instead
#      of erroring, so nothing warns you.
#
# `--topo-order --reverse` is still required: it keeps each branch's own commits
# contiguous instead of interleaved by author date. It does NOT make adjacent
# indices ancestor-related — with merged side branches a commit can legitimately
# be listed after its own descendants. So adjacency is verified per pair rather
# than assumed:
# `window_breaks` for windows, the `lin` column for peek. Never treat history
# order as ancestry order.
#
# Pathspec filtering alone is enough here — no per-commit file-list loop (that
# cost ~35s on this repo's 2,700 commits; this is ~0.1s).
if [[ ! -s "$LIST" ]]; then
  rm -f "$CACHE_DIR/$SLUG".*.codecommits.tsv
  git log --reverse --topo-order --format='%H%x09%ad%x09%s' --date=short "$BASE_SHA..HEAD" -- "${PATHS_ARR[@]}" > "$LIST.tmp.$$"
  awk -F'\t' 'BEGIN{OFS="\t"} {gsub(/[\t\r\n]/," ",$3); print $1,$2,$3}' "$LIST.tmp.$$" > "$LIST"
  rm -f "$LIST.tmp.$$"
fi

COUNT="$(wc -l < "$LIST" | tr -d ' ')"
[[ "$COUNT" -gt 0 ]] || { echo "ERROR=no commits matched pathspec ($RH_PATHS_DISPLAY) in $BASE_SHA..HEAD"; exit 4; }

if [[ "$mode" == ticket ]]; then
  # Code commits mentioning a Trac ticket (Fixed #N or Refs #N).
  t="${2:?window.sh ticket needs a ticket number}"
  t="${t#\#}"
  echo "TICKET=$t"
  echo "---TABLE---"
  printf 'idx\tsha8\tdate\tsubject\n'
  awk -F'\t' -v pat="#$t([^0-9]|$)" '$3 ~ pat {printf "%d\t%s\t%s\t%.90s\n", NR, substr($1,1,8), $2, $3}' "$LIST"
  exit 0
fi

idx_of() { awk -F'\t' -v s="$1" 'index($1,s)==1{print NR; f=1; exit} END{if(!f) exit 1}' "$LIST"; }
sha_at() { awk -F'\t' -v n="$1" 'NR==n{print $1}' "$LIST"; }

# Is index i's commit an ancestor of index i+1's? A window where every adjacent
# pair passes can be described by one `first^..last` range. One that does not is
# interleaved with a side branch, and any two-dot range across it reports the
# wrong diff — git silently picks a merge base instead of erroring.
is_ancestor() { git merge-base --is-ancestor "$1" "$2" 2>/dev/null; }

# window_breaks START END -> space-separated indices i where sha(i) is NOT an
# ancestor of sha(i+1). Empty output means the window is linear.
window_breaks() {
  local i prev cur br=""
  for ((i = $1 + 1; i <= $2; i++)); do
    prev="$(sha_at "$((i - 1))")"; cur="$(sha_at "$i")"
    is_ancestor "$prev" "$cur" || br+="$((i - 1))>$i "
  done
  printf '%s' "${br% }"
}

# Aggregate each commit's own numstat across the window. Costs one git call per
# commit instead of one range diff, but is always correct: it does not require
# the commits to be linearly related. The pathspec is filtered in awk, never
# passed to `git show <sha>` — see the walk-back trap documented in SKILL.md.
window_numstat() {
  local i sh
  for ((i = $1; i <= $2; i++)); do
    sh="$(sha_at "$i")"
    git show --format= --numstat -M "$sh" 2>/dev/null
  done \
    | awk -F'\t' -v re="$TRACK_RE" -v xre="$EXCLUDE_RE" 'NF>=3 {
        p=$3; add=$1; del=$2;
        if (add=="-") add=0; if (del=="-") del=0;
        # canonical TRACK_RE filter: exactly the paths PATHS_ARR selected
        if (p ~ re && p !~ xre) { A[p]+=add; D[p]+=del }
      }
      END { for (k in A) printf "%d\t%d\t%s\n", A[k], D[k], k }' \
    | sort -rn
}

case "$mode" in
  first) start=1; end=$(( ${2:-$RH_LIMIT} < COUNT ? ${2:-$RH_LIMIT} : COUNT )); ;;
  at)    n="${2:?window.sh at needs an index}"; start="$n"; end="$n"; ;;
  after)
    cur="${2:?window.sh after needs a cursor sha}"
    ci="$(idx_of "$cur")" || { echo "ERROR=cursor not in filtered list: $cur"; echo "HINT=use 'jump <sha>' or clear the ledger cursor"; exit 3; }
    start=$(( ci + 1 )); end=$(( start + ${3:-$RH_LIMIT} - 1 ))
    ;;
  jump)
    ref="${2:?window.sh jump needs a sha or ref}"
    full="$(git rev-parse --verify "$ref^{commit}" 2>/dev/null)" || { echo "ERROR=unknown ref: $ref"; exit 3; }
    ci="$(idx_of "$full")" || { echo "ERROR=$full does not touch $RH_PATHS_DISPLAY (or predates BASE)"; echo "HINT=pick a commit that changes django/** after the 3.0 release"; exit 3; }
    start="$ci"; end=$(( start + ${3:-$RH_LIMIT} - 1 ))
    ;;
  peek)
    # Churn report so the model can decide where a lesson should end instead of
    # trusting a fixed count. start defaults to the ledger cursor + 1.
    from="${2:-}"
    if [[ -z "$from" ]]; then
      c=""; [[ -f "$LEDGER" ]] && c="$(sed -n 's/.*"cursor":[[:space:]]*"\([0-9a-f]*\)".*/\1/p' "$LEDGER" | head -1)"
      if [[ -n "$c" ]]; then
        # Do not silently fall back to index 1 when the cursor sha is missing
        # from the (re)built listing — e.g. after a rebase or a pathspec change.
        # Restarting from the beginning would re-teach the whole history.
        ci_c="$(idx_of "$c" || true)"
        if [[ -z "$ci_c" ]]; then
          echo "ERROR=ledger cursor $c not in the code-commit listing"
          echo "HINT=history or RH_PATHS changed since the cursor was recorded; run 'window.sh jump <sha>' or 'ledger.sh cursor $SLUG <sha> <s> <e>' to repair, or pass an explicit start: peek <start>"
          exit 3
        fi
        from=$(( ci_c + 1 ))
      else from=1; fi
    fi
    n="${3:-25}"
    to=$(( from + n - 1 )); (( to > COUNT )) && to="$COUNT"
    (( from > COUNT )) && { echo "REACHED_END=1"; exit 0; }
    printf 'REPO_SLUG=%s\nCODE_COMMITS=%s\nPEEK_FROM=%s\nPEEK_TO=%s\nLEDGER=%s\n' "$SLUG" "$COUNT" "$from" "$to" "$LEDGER"
    echo "---CHURN---"
    printf 'idx\tsha8\tfiles\tplus\tminus\tnet\tnewmod\ttkt\tmerge\tlin\tsubject\n'
    awk -F'\t' -v a="$from" -v b="$to" 'NR>=a && NR<=b {print NR"\t"$1}' "$LIST" \
    | while IFS=$'\t' read -r i sha; do
        # CRITICAL: never pass a pathspec to `git log -1`. If the commit does not touch
        # those paths, git walks back and returns an ANCESTOR's diff. Also never combine
        # --diff-filter with a pathspec; same walk-back. Instead take the whole commit
        # once and filter in awk by path.
        row=$(git log -1 --format='%x01%P%x01' --numstat "$sha" | awk -v re="$TRACK_RE" -v xre="$EXCLUDE_RE" '
            /^\x01/ { split($0, f, "\x01"); np = split(f[2], pp, " "); next }
            NF==3 {
              p = ($1=="-" ? 0 : $1); d = ($2=="-" ? 0 : $2)
              if ($3 ~ re && $3 !~ xre) { plus += p; minus += d; files++ }
            }
            END { print plus+0, minus+0, files+0, np+0 }')
        read -r plus minus files np <<<"$row"
        # Added source modules: A-status letters from name-status, no pathspec.
        newm=$(git log -1 --format= --name-status "$sha" \
               | awk -v re="$TRACK_RE" -v xre="$EXCLUDE_RE" '$1 ~ /^A/ && $2 ~ re && $2 !~ xre {n++} END{print n+0}')
        merge=$(( np > 1 ? 1 : 0 ))
        # Primary Trac ticket: the 'Fixed #N' the squash commit names, else first #N.
        subj_full=$(awk -F'\t' -v n="$i" 'NR==n{print $3}' "$LIST")
        tkt=$(printf '%s' "$subj_full" | { grep -oE 'Fixed #[0-9]+' || true; } | head -1 | { grep -oE '[0-9]+' || true; })
        [[ -n "$tkt" ]] || tkt=$(printf '%s' "$subj_full" | { grep -oE '#[0-9]+' || true; } | head -1 | tr -d '#')
        [[ -n "$tkt" ]] || tkt="-"
        # lin=0 means the previous code commit is NOT an ancestor of this one:
        # history order and ancestry diverge here (a side branch landed later than
        # it was written). A lesson window spanning that point cannot be read as
        # one `first^..last` diff — see WINDOW_LINEAR from `window.sh at/jump`.
        prev="$(awk -F'\t' -v n="$i" 'NR==n-1{print $1}' "$LIST")"
        if [[ -z "$prev" ]]; then lin="-"; elif is_ancestor "$prev" "$sha"; then lin="1"; else lin="0"; fi
        subj=$(printf '%.46s' "$subj_full")
        printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$i" "${sha:0:8}" "$files" "$plus" "$minus" "$((plus-minus))" "$newm" "$tkt" "$merge" "$lin" "$subj"
      done
    echo "---HEURISTIC---"
    echo "budget_guidance=stop when cumulative net ~= 400-700 lines, or a theme closes, or 15 commits reached"
    echo "lineage_guidance=prefer windows where every lin=1; a lin=0 row means this commit sits on a side branch relative to its predecessor, so end the lesson before it or expect DIFF_MODE=per-commit-aggregate"
    echo "merge_note=merge=1 rows show only conflict-resolution changes; their real content arrived with ancestors already listed earlier"
    exit 0
    ;;
  list)
    printf 'REPO_SLUG=%s\nROOT=%s\nTOTAL_COMMITS=%s\nCODE_COMMITS=%s\nPATHSPEC=%s\nBASE_SHA=%s\nLEDGER=%s\nLISTING=%s\n' \
      "$SLUG" "$ROOT" "$TOTAL_ALL" "$COUNT" "$RH_PATHS_DISPLAY" "$BASE_SHA" "$LEDGER" "$LIST"
    echo "---TABLE---"
    printf 'idx\tsha8\tdate\tsubject\n'
    head -n "${2:-40}" "$LIST" | awk -F'\t' '{printf "%d\t%s\t%s\t%.70s\n", NR, substr($1,1,8), $2, $3}'
    exit 0
    ;;
  status)
    printf 'REPO_SLUG=%s\nROOT=%s\nTOTAL_COMMITS=%s\nCODE_COMMITS=%s\nPATHSPEC=%s\nBASE_SHA=%s\nBASE_SUBJECT=%s\nLEDGER=%s\n' \
      "$SLUG" "$ROOT" "$TOTAL_ALL" "$COUNT" "$RH_PATHS_DISPLAY" "$BASE_SHA" "$BASE_SUBJECT" "$LEDGER"
    cursor=""
    if [[ -f "$LEDGER" ]]; then
      cursor="$(sed -n 's/.*"cursor":[[:space:]]*"\([0-9a-f]*\)".*/\1/p' "$LEDGER" | head -1)"
      done_n="$(python3 -c 'import json,sys;print(len(json.load(open(sys.argv[1])).get("lessons",[])))' "$LEDGER" 2>/dev/null || echo 0)"
      echo "LEDGER_EXISTS=1"
      echo "LESSONS_LOGGED=${done_n:-0}"
    else
      echo "LEDGER_EXISTS=0"
    fi
    if [[ -n "$cursor" ]]; then
      ci="$(idx_of "$cursor" || true)"
      echo "CURSOR=$cursor"
      echo "CURSOR_INDEX=${ci:-unknown}"
      if [[ -n "$ci" && "$ci" -ge "$COUNT" ]]; then
        echo "REACHED_END=1"; exit 0
      fi
      start=$(( ${ci:-0} + 1 )); end=$(( start + RH_LIMIT - 1 ))
    else
      echo "CURSOR=none"
      start=1; end="$RH_LIMIT"
    fi
    ;;
  *) echo "usage: window.sh {first|at|after|jump|ticket|release|list|status|invalidate} [args]" >&2; exit 64 ;;
esac

if (( start > COUNT )); then
  echo "REACHED_END=1"; echo "CODE_COMMITS=$COUNT"; echo "LAST_CODE_COMMIT=$(tail -1 "$LIST" | cut -f1)"
  exit 0
fi
(( end > COUNT )) && end="$COUNT"

first_sha="$(sha_at "$start")"; last_sha="$(sha_at "$end")"

# Ancestry check before anything is diffed. A window whose commits are not a
# chain cannot be described by one range, so we aggregate per-commit numstats
# instead and say so loudly — the lesson's churn budget and its "what changed"
# narrative both depend on this being the real work and not a merge-base artefact.
BREAKS="$(window_breaks "$start" "$end")"
if [[ -n "$BREAKS" ]]; then
  DIFF_MODE="per-commit-aggregate"
  echo "WINDOW_LINEAR=0"
  echo "WINDOW_BREAKS=$BREAKS"
  echo "WINDOW_NOTE=these adjacent code commits are not ancestor-related (side branches interleaved in history order); RANGE below is informational only. Read FILES from the per-commit aggregation."
else
  DIFF_MODE="range"
  echo "WINDOW_LINEAR=1"
fi
# Range forms, all two-dot (A..B means "the diff from tree A to tree B"):
#   multi-commit, non-root : first^..last   — includes what the first commit added
#   multi-commit, root     : first..last    — first has no parent; its own content
#                                           is unreachable by diff. window.sh
#                                           reports it separately as ROOT_NOTE.
#   single commit          : prev..last     — NOT a bare sha: `git diff <sha>`
#                                           silently diffs against the *working
#                                           tree*, which on a mature checkout
#                                           shows every file added since that
#                                           commit.
prev_of() { git rev-parse --verify "$1^" 2>/dev/null || true; }

ROOT_COMMIT=""
if [[ "$start" == "$end" ]]; then
  p="$(prev_of "$last_sha")"
  if [[ -n "$p" ]]; then
    RANGE="$p..$last_sha"; RANGE_KIND="single"
  else
    # The root commit has no tree to diff *from*. `git diff <root>` would fall
    # back to the working tree and report every file added in the 2,700 commits
    # since, so force an empty baseline instead.
    EMPTY_TREE="$(git hash-object -t tree /dev/null)"
    RANGE="$EMPTY_TREE..$last_sha"; RANGE_KIND="single-root"; ROOT_COMMIT="$last_sha"
  fi
else
  p="$(prev_of "$first_sha")"
  if [[ -n "$p" ]]; then
    RANGE="$p..$last_sha"; RANGE_KIND="normal"
  else
    RANGE="$first_sha..$last_sha"; RANGE_KIND="root-inclusive"
    root_files="$(git show --numstat --format= "$first_sha" -- "${PATHS_ARR[@]}" 2>/dev/null | grep -c . || true)"
    root_lines="$(git show --numstat --format= "$first_sha" -- "${PATHS_ARR[@]}" 2>/dev/null | awk '{s+=$1} END{print s+0}')"
    echo "ROOT_FILES=${root_files:-0}"
    echo "ROOT_PLUS=${root_lines:-0}"
    echo "ROOT_NOTE=window starts at the root commit; those ${root_files:-0} files (${root_lines:-0} added lines) are invisible to RANGE diffs by construction. Read them with 'git show $first_sha:<path>', and count them into the lesson's churn budget."
  fi
fi

printf 'REPO_SLUG=%s\nROOT=%s\nTOTAL_COMMITS=%s\nCODE_COMMITS=%s\n' "$SLUG" "$ROOT" "$TOTAL_ALL" "$COUNT"
printf 'BASE_SHA=%s\nBASE_SUBJECT=%s\n' "$BASE_SHA" "$BASE_SUBJECT"
printf 'WINDOW_START_INDEX=%s\nWINDOW_END_INDEX=%s\nWINDOW_SIZE=%s\n' "$start" "$end" $(( end - start + 1 ))
printf 'WINDOW_FIRST_SHA=%s\nWINDOW_LAST_SHA=%s\nRANGE=%s\nRANGE_KIND=%s\nPATHSPEC=%s\nLEDGER=%s\nLISTING=%s\n' \
  "$first_sha" "$last_sha" "$RANGE" "$RANGE_KIND" "$RH_PATHS_DISPLAY" "$LEDGER" "$LIST"
[[ -n "$ROOT_COMMIT" ]] && { echo "ROOT_COMMIT=$ROOT_COMMIT"; echo "ROOT_NOTE=this is the repository's first commit; RANGE uses the empty tree as baseline, so every file below counts as added."; }
echo "---TABLE---"
printf 'idx\tsha8\tdate\tsubject\n'
awk -F'\t' -v a="$start" -v b="$end" 'NR>=a && NR<=b {printf "%d\t%s\t%s\t%.90s\n", NR, substr($1,1,8), $2, $3}' "$LIST"
echo "---DIFF_MODE=$DIFF_MODE---"
echo "---FILES (lines touched across window)---"
if [[ "$DIFF_MODE" == "range" ]]; then
  git diff --numstat "$RANGE" -- "${PATHS_ARR[@]}" 2>/dev/null \
    | sort -rn | head -15 | awk -F'\t' '{printf "%s+\t%s-\t%s\n", $1, $2, $3}'
  NEW_FILES="$(git diff --name-status --diff-filter=A "$RANGE" -- "${PATHS_ARR[@]}" 2>/dev/null | awk '{print $2}')"
else
  window_numstat "$start" "$end" | head -15 | awk -F'\t' '{printf "%s+\t%s-\t%s\n", $1, $2, $3}'
  # "New" only means added and never deleted inside the window; with side
  # branches an aggregate add-count can be net-zero, so list conservatively.
  NEW_FILES="$(window_numstat "$start" "$end" | awk -F'\t' '$2==0 {print $3}')"
fi
echo "---NEW SOURCE FILES IN WINDOW---"
printf '%s\n' "$NEW_FILES" | { grep . || true; } | head -20
echo "---DJANGO VERSION AT WINDOW END---"
{ git show "$last_sha:django/__init__.py" 2>/dev/null || echo "(no django/__init__.py at $last_sha)"; } | head -6
echo "---RELEASE FIRST LANDED IN---"
marker="$(git rev-list --reverse --grep='^Finalized release notes for Django [0-9]' "$last_sha..HEAD" | head -1 || true)"
if [[ -n "$marker" ]]; then
  git log -1 --format='%s' "$marker" | sed -nE 's/.*Django ([0-9]+\.[0-9]+).*/RELEASE=\1/p'
else
  echo "RELEASE=unreleased-main"
fi
echo "---SOURCE FILE COUNT AT WINDOW END---"
git ls-tree -r --name-only "$last_sha" -- django 2>/dev/null | { grep -v '^django/conf/locale/' || true; } | wc -l | tr -d ' '
