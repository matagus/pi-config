#!/usr/bin/env bash
# git-clean-worktrees — remove git worktrees whose branches are fully merged
# into the base branch and have no uncommitted changes, then delete those
# local branches. Remote branches are never touched.
#
# Usage: git-clean-worktrees.sh [--dry-run] [--base <branch>] [--keep <branch>]...
#   --dry-run        report what would be removed, change nothing
#   --base <branch>  merge target (default: main, falls back to master)
#   --keep <branch>  never remove this branch's worktree (repeatable)
set -euo pipefail

DRY_RUN=0
BASE=""
KEEP=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run|-n) DRY_RUN=1; shift ;;
    --base) BASE="$2"; shift 2 ;;
    --keep) KEEP+=("$2"); shift 2 ;;
    -h|--help) grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done

git rev-parse --git-dir >/dev/null 2>&1 || { echo "Not a git repository." >&2; exit 1; }

if [[ -z "$BASE" ]]; then
  if git show-ref --verify --quiet refs/heads/main; then BASE=main
  elif git show-ref --verify --quiet refs/heads/master; then BASE=master
  else echo "No main/master branch found; pass --base <branch>." >&2; exit 1; fi
fi
git show-ref --verify --quiet "refs/heads/$BASE" || { echo "Base branch '$BASE' does not exist." >&2; exit 1; }

MAIN_WT="$(git rev-parse --path-format=absolute --git-common-dir)"
MAIN_WT="$(dirname "$MAIN_WT")"

is_kept() { local k; for k in ${KEEP[@]+"${KEEP[@]}"}; do [[ "$1" == "$k" ]] && return 0; done; return 1; }

removed=0 skipped=0
wt_path="" wt_branch=""

process_worktree() {
  [[ -z "$wt_path" ]] && return
  local path="$wt_path" branch="$wt_branch"
  wt_path=""; wt_branch=""
  [[ "$path" == "$MAIN_WT" ]] && return
  if [[ -z "$branch" ]]; then
    echo "SKIP  $path (detached HEAD)"; skipped=$((skipped+1)); return
  fi
  if is_kept "$branch"; then
    echo "SKIP  $path ($branch: kept via --keep)"; skipped=$((skipped+1)); return
  fi
  if ! git merge-base --is-ancestor "$branch" "$BASE"; then
    echo "SKIP  $path ($branch: not merged into $BASE)"; skipped=$((skipped+1)); return
  fi
  if [[ -n "$(git -C "$path" status --porcelain 2>/dev/null)" ]]; then
    echo "SKIP  $path ($branch: uncommitted changes)"; skipped=$((skipped+1)); return
  fi
  if [[ "$DRY_RUN" == 1 ]]; then
    echo "WOULD REMOVE  $path ($branch: merged into $BASE, clean)"
  else
    git worktree remove "$path"
    git branch -d "$branch" >/dev/null
    echo "REMOVED  $path (branch $branch deleted)"
  fi
  removed=$((removed+1))
}

while IFS= read -r line || [[ -n "$line" ]]; do
  case "$line" in
    worktree\ *) process_worktree; wt_path="${line#worktree }" ;;
    branch\ refs/heads/*) wt_branch="${line#branch refs/heads/}" ;;
    "") process_worktree ;;
  esac
done < <(git worktree list --porcelain; echo)
process_worktree

[[ "$DRY_RUN" == 0 ]] && git worktree prune

verb="Removed"; [[ "$DRY_RUN" == 1 ]] && verb="Would remove"
echo "---"
echo "$verb $removed worktree(s); skipped $skipped. Base: $BASE."
exit 0