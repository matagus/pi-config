# Hardening checklist for Rust integration tests

Distilled from real-world flake postmortems (daemon e2e suites, port TOCTOU
CI failures) and an adversarial review cycle. Every item maps to a bug that
actually shipped somewhere. Check each applicable item before calling a test
done.

## Process lifecycle

- [ ] **Leak on panic**: any process the test spawns is killed on *every*
      exit path. Pattern: a guard struct holding `Option<Pid>` whose `Drop`
      sends SIGKILL; arm it immediately after learning the PID, disarm only
      after verified clean shutdown. Cleanup code placed after assertions
      does NOT run when an assertion fails.
- [ ] **Zombies**: a spawned child that exits must be reaped (`wait()` /
      `try_wait()` loop / a reaper thread), or `is_running(pid)` sees a
      zombie as alive.
- [ ] **Unbounded waits**: no plain `child.wait()` on a process that could
      hang. Poll `try_wait()` against a deadline; on timeout kill + reap +
      `bail!` with the timeout in the message.
- [ ] **Identity, not liveness**: `kill(pid, None)` succeeding only proves
      *some* process exists (PID reuse). Where the platform allows
      (`/proc` on Linux), verify the command line matches the expected
      component; gate with `cfg!(target_os = "linux")` and comment why.
- [ ] **Never `pkill`/`killall` by name** in cleanup — it kills the user's
      own processes and other tests' processes. Signal exact PIDs only.

## Timing and polling

- [ ] **No busy-spin**: every retry loop sleeps between attempts
      (~100ms `POLL_INTERVAL`). A connect-refused loop without sleep burns
      CPU and hammers the socket for the whole timeout window.
- [ ] **Generous deadlines**: ~10s for startup/readiness under CI load;
      real projects have had to bump 3s → 10s after load flakes. Short
      per-attempt RPC timeouts are fine; the overall deadline is what
      matters.
- [ ] **Deadline covers success too**: check the deadline around the whole
      operation, not only in the error arm — a slow-but-successful reply
      after the deadline should not silently pass.
- [ ] **One deadline mechanism**: if a helper enforces a deadline, do not
      wrap it in `tokio::time::timeout` with the same duration; the double
      `??` is a smell and the outer error loses the inner context.
- [ ] **Readiness by behavior, not sleep**: probe the actual service
      (ping command, health endpoint) instead of `sleep(1)` and hope.

## Ports and addresses

- [ ] **No fixed ports** in tests. Use the repo's free-address helper or
      bind to `127.0.0.1:0`.
- [ ] **TOCTOU acknowledged**: bind-drop-rebind can race under parallel
      tests. Prefer handing the pre-bound listener to the code under test
      if its API allows; otherwise use a helper that dedups ports across
      the test binary and note the residual race in a comment.
- [ ] **Per-test isolation**: tempdirs (`tempfile::tempdir()`) for PID
      files, logs, sockets; nothing shared or left in `$HOME`/`/tmp` roots.

## Assertions and errors

- [ ] **Context everywhere**: test and helpers return `anyhow::Result<()>`;
      every fallible step gets `.context("what was being attempted")`;
      failure messages include the offending value (`{error:#}`, `{reply}`,
      `{exit}`). Bare `.unwrap()` reserved for obviously-infallible setup.
- [ ] **JSON access**: `value.get("key").and_then(|v| v.as_str())` compared
      to `Some("expected")`, with the whole value in the assert message —
      indexing yields `Null` and a useless diff on missing keys.
- [ ] **Observable side effects asserted**: PID file removed after stop,
      log file non-empty, exit status checked with the status in the
      message (`ensure!(exit.success(), "... {exit}")`).
- [ ] **Error paths tested as their own tests** when in scope: assert the
      error message content, and assert the system was left alone (process
      still running, file untouched).

## Structure, DRY, idioms

- [ ] **Black-box**: public API / real binary via
      `env!("CARGO_BIN_EXE_<name>")`; no reaching into private internals.
- [ ] **Reuse repo utilities** (testing helpers, runtime functions) before
      writing new ones; extend existing `tests/*.rs` modules and shared
      helpers rather than duplicating them.
- [ ] **Helpers named for behavior**: `wait_for_pid_file` (it waits), not
      `read_pid_file`; domain terms (`discovery start`) over generic
      jargon (`launcher`).
- [ ] **Extract at repetition or concept-naming**, not speculatively; two
      small explicit loops beat one generic retry framework.
- [ ] **Named fields over tuple structs** when the field is assigned from
      outside (`guard.daemon = Some(pid)` reads; `guard.0 = ...` doesn't).
- [ ] **Match arms as expressions**: `Err(_) if before_deadline =>
      sleep(POLL).await` — no `let _ = error;` binding tricks.
- [ ] **Honor lint config**: clippy.toml thresholds (nesting, cognitive
      complexity, too-many-lines); use `ensure!`/guard clauses to flatten.
- [ ] **Comments explain why** (platform gates, grace periods, ownership
      of the PID file), never restate the code; delete stale comments.
- [ ] **Arrange / Act / Assert** sections when the repo uses them; test
      names are sentences stating the guarantee.

## Verification

- [ ] New test green twice in a row (order/state dependence check).
- [ ] Whole touched test file run; failures compared to the pre-change
      baseline; pre-existing platform failures reported, not "fixed".
- [ ] `cargo clippy --tests` zero new warnings; `cargo fmt --check` clean.
- [ ] `cargo nextest run` if available (per-test process isolation).
- [ ] No leaked processes/ports after the run.