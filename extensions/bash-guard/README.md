# bash-guard (pi extension)

Intercepts agent-issued `bash` tool calls and applies different protection depending on the
session type (main vs spawned subagent) and, in the main session, whether bash-guard is enabled.

## Modes

Behaviour is determined at registration time via the `PI_SUBAGENT_DEPTH` environment variable,
which pi-subagents injects into every spawned process.

### Main session (`PI_SUBAGENT_DEPTH` = 0 or unset)

Defaults to **autonomous (bash-guard OFF)**: no confirmation prompts, but a hard-block floor
still stops catastrophic operations. Toggle interactive prompting for the session with
`/bash-guard`, or start with `--bash-guard-enabled` to begin in interactive mode.

#### Autonomous mode (default)

No prompts. These commands are hard-blocked outright:

- Recursive deletion (`rm -r` / `-rf` / `-Rf`), `sudo`, `curl`/`wget` piped to a shell
- Filesystem/disk destruction: `mkfs*`, `newfs_*`, `wipefs`,
  `diskutil erase/zeroDisk/secureErase/reformat`, `dd of=/dev/…`, `parted`, `fdisk`,
  `gdisk`, `sgdisk`, `cryptsetup`, `zpool`
- System power: `shutdown`, `reboot`, `halt`, `poweroff`
- Infrastructure teardown: `terraform destroy`, `kubectl delete`, `aws s3 rm --recursive`
- Destructive git: `git reset --hard`, `git clean -f`, `git reflog expire`, `git gc --prune`
- Force-push: `git push --force` / `-f` / `--force-with-lease`, and `+refspec` forms like
  `git push origin +main` (plain `git push` still passes)

Everything else runs without asking, including routine git (`add`, `commit`, `pull`, `push`).

#### Interactive mode (opt-in via `/bash-guard` or `--bash-guard-enabled`)

- Heuristically detects destructive/questionable commands via shell-aware parsing
- Prompts for **any** `git ...` command (escalates severity for especially risky ones: `git rm`,
  `git reset --hard`, `git clean -fdx`, `git push --force`, `git push +refspec`, `git reflog expire`, `git gc --prune`)
- Prompts for disk/volume tooling: `diskutil`, `hdiutil`, `mkfs*`, `newfs_*`, `wipefs`, `parted`,
  `fdisk`, `gdisk/sgdisk`, `cryptsetup`, `pvcreate/vgcreate/lvcreate`, `zpool`, `lsblk`
- Prompts for: `rm`/`rmdir`/`unlink`, `sudo`, `find -delete`, `dd`, `truncate`, `sed -i`,
  `perl -pi`, `chmod/chown -R`, `mv/cp --force`, `kill`/`pkill`/`killall`, `shutdown`/`reboot`,
  `systemctl stop/disable`, `curl|sh`/`wget|sh`, `kubectl delete`, `terraform destroy`,
  `aws s3 rm --recursive`, `gcloud delete`, shell redirections (`>`, `>>`, `2>`), pipes
- Shows a 2-option dialog: **Run** / **Abort**
- If aborted, the tool call is blocked and the model receives a clear reason
- Remembers recently aborted commands for 60 s to prevent retry loops

### Subagent (`PI_SUBAGENT_DEPTH` ≥ 1) — headless hard-block

Spawned subagents have no UI (stdin is `/dev/null`), so prompting is impossible. Instead,
a focused set of catastrophic/unrecoverable operations is hard-blocked with no user interaction:

| Pattern | Reason |
|---|---|
| `rm -r` / `-rf` / `-Rf` | Recursive deletion |
| `sudo` | Elevated privileges |
| `curl\|sh`, `wget\|sh` | Pipe to shell (remote code execution) |
| `mkfs*`, `newfs_*` | Filesystem formatting |
| `wipefs` | Disk signature wipe |
| `diskutil erase/zeroDisk/secureErase/reformat` | Destructive disk operation |
| `dd of=/dev/…` | Raw disk write |
| `parted`, `fdisk`, `gdisk`, `sgdisk` | Partition table management |
| `cryptsetup` | Disk encryption management |
| `zpool` | ZFS pool management |
| `shutdown`, `reboot`, `halt`, `poweroff` | System power operation |
| `terraform destroy` | Infrastructure teardown |
| `kubectl delete` | Kubernetes resource deletion |
| `aws s3 rm --recursive` | Bulk S3 deletion |
| `git commit` | Main-session operation |
| `git pull` | Main-session operation |
| `git push` | Main-session operation |
| `git reset --hard` | Discard all uncommitted changes |
| `git clean -f` | Delete untracked files |
| `git reflog expire` | Remove recovery history |
| `git gc --prune` | Prune unreachable objects |

All other commands (including routine git operations) pass through unaffected.

## Install

Auto-discovered from `~/.pi/agent/extensions/bash-guard/`. Run `/reload` in pi.

## Notes

- Scope: `bash` tool calls only (`write`/`edit` and user `!` commands are not intercepted).
- `/bash-guard`: toggle between autonomous (default) and interactive for the session.
  Session-local; not persisted across reloads or restarts.
- `--bash-guard-enabled`: start the session in interactive mode.
- `--bash-guard-auto-allow`: in interactive mode, allows flagged commands when there is no UI
  (e.g. running pi non-interactively). Has no effect in subagent sessions or in autonomous mode.
