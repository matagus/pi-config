---
description: Remove git worktrees merged into main (clean only); pass --dry-run to preview
deterministic:
  script:
    path: ../scripts/git-clean-worktrees.sh
  handoff: on-failure
  timeout: 60000
---
The worktree cleanup script failed. Diagnose the error output above and suggest a fix. Do not remove anything manually without confirming with the user.