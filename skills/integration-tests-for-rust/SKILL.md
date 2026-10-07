---
name: integration-tests-for-rust
description: Add high-quality integration tests to a Rust project, in the repo's own style. Writes black-box tests under tests/ that spawn real binaries/processes when needed, hardened against the classic flake-and-leak bugs (orphaned daemons on panic, unbounded waits, busy-spin readiness loops, port TOCTOU races, weak assertions, context-free unwraps). Use when the user asks to add/write/improve integration tests for a Rust crate, test a CLI or daemon end-to-end, cover a component's start/stop lifecycle, or invokes /integration-tests-for-rust with an optional description of which tests to add.
---

# Integration tests for Rust

Add integration tests that a reviewer would accept on a real Rust project:
black-box, deterministic-under-load, leak-free, DRY, idiomatic, and consistent
with the conventions of the repository where this runs.

Read `references/hardening-checklist.md` and `references/exemplar.rs` (next to
this file) **before writing any test**. The checklist is the contract; the
exemplar shows the target shape for process/daemon tests.

## Step 0 — Scope

The user may append a request after the command, e.g.
`/skill:integration-tests-for-rust cover discovery stop and restart`.

- **If a request is present**: use it as the scope. Ask nothing unless it is
  ambiguous about *which behavior* to test.
- **If omitted**: ask **at most 3 questions** via `ask_user_question` (one call,
  skip any you can already answer from the repo):
  1. **Target** — Which component/CLI command/module should the tests cover?
     (Offer concrete options discovered from the repo: subcommands, public
     APIs, existing `tests/` gaps.)
  2. **Depth** — Happy path only, or also failure paths (bad input, timeouts,
     crash/cleanup behavior)?
  3. **Constraints** — Anything the tests must avoid or assume? (e.g. no
     network beyond localhost, no Docker, must run on macOS + Linux, CI time
     budget.)
- Never ask more than 3 questions total. If no interactive user is available,
  pick the highest-value uncovered public behavior, state the choice, proceed.

## Step 1 — Learn the repo before writing

Do all of this before authoring code; match what you find, not preferences:

1. Read `AGENTS.md` / `CLAUDE.md` / `CONTRIBUTING.md` if present.
2. Read `Cargo.toml`: dev-dependencies (reuse `tempfile`, `anyhow`, `nix`,
   `tokio`, `assert_cmd`, etc. if already there — do **not** add new
   dependencies without asking), `[lints]`, features like `test-support`.
3. Read `clippy.toml` / `rustfmt.toml` and honor thresholds (nesting,
   cognitive complexity, line counts).
4. Study existing `tests/*.rs`: module layout (`mod start`, `mod stop`…),
   import ordering/grouping, naming (`snake_case` sentences for test names),
   comment style (`// Arrange / Act / Assert`, doc comments on helpers),
   error handling (`-> Result<()>` + `.context()` vs `unwrap`), and shared
   helpers (`tests/common/mod.rs` or crate-root fns). Extend existing files
   and reuse existing helpers instead of creating parallel ones.
5. Find the library's own testing utilities (e.g. `net::testing::free_address`,
   runtime helpers like `is_running`, `terminate`, `PidFile`) and prefer them
   over hand-rolled equivalents.
6. Record verification commands: `cargo test --test <file> <filter>`,
   `cargo clippy --tests`, `cargo fmt --check`; `cargo nextest run` if
   installed (offer to install it only if the suite has parallelism flakes).
7. Run the existing suite once to record a baseline. Pre-existing failures
   (e.g. Linux-only `/proc` tests failing on macOS) must be reported as
   baseline, never "fixed" by editing unrelated tests.

## Step 2 — Design the tests

- One behavior per test; name it as a sentence describing the guarantee
  (`discovery_start_launches_the_daemon_and_writes_the_pid_file`).
- Black-box: exercise the public API or the real binary
  (`env!("CARGO_BIN_EXE_<name>")`), not private internals.
- Prefer domain vocabulary from the project (`discovery start`, `daemon`,
  `pid file`) over generic jargon (`launcher`, `helper`, `data`).
- Plan the failure paths the user asked for: each gets its own test with the
  same hardening, not an afterthought branch inside the happy-path test.
- DRY rule: extract a helper when a block repeats or when a concept deserves
  a name (`wait_for_pid_file`); do **not** build generic retry/framework
  abstractions for two small loops — explicit beats compact.

## Step 3 — Write with the hardening contract

Apply every applicable item in `references/hardening-checklist.md`. The
non-negotiables for any test that spawns a process:

1. **Kill-on-drop guard** armed as soon as the PID is known, disarmed only
   after verified clean shutdown — a failed assertion must never leak a
   daemon or hold ports.
2. **Every wait is bounded** (child exit, PID-file appearance, readiness
   ping) with a generous deadline (~10s) and a poll interval (~100ms) —
   never an unbounded `wait()`, never a busy-spin.
3. **One deadline mechanism per wait** — no outer timeout wrapping a helper
   that already enforces the same deadline (no `??` chains).
4. **Context on every fallible step**: helpers return `anyhow::Result`,
   `.context("what was being attempted")`, `bail!` with the last error and
   the deadline; bare `.unwrap()` only where infallibility is obvious
   (tempdir, static paths).
5. **Strong assertions with messages**: check identity, not just liveness
   (PID reuse!); use `.get(...)` on JSON, include the actual value in the
   failure message; assert observable side effects (log written, PID file
   removed).
6. **Port allocation** via the repo's helper or bind-to-`:0`; acknowledge
   the bind-drop-rebind TOCTOU in a comment; prefer listener handoff if the
   code supports it. Never fixed ports, never `pkill` by name.
7. **Platform honesty**: gate `/proc`-dependent checks with
   `cfg!(target_os = "linux")` (or `#[cfg]`), keep the rest POSIX-portable;
   say in a comment *why* a check is gated.
8. Comments explain **why**, never restate what; no stale comments.

## Step 4 — Verify incrementally

For each test added:

1. `cargo test --test <file> <new_test_name>` until green (also run it a
   second time to catch order/leftover-state dependence).
2. `cargo clippy --tests` → zero new warnings; `cargo fmt` → clean.
3. Run the whole touched test file; compare failures against the Step 1
   baseline — anything new is yours to fix.
4. If `cargo-nextest` is available, confirm under it too
   (`cargo nextest run --test <file> -E 'test(<name>)'`).
5. Check for leaked processes after the run (the guard should make this
   a non-event; verify anyway on the first run).

Never weaken an assertion or edit an unrelated test to get green.

## Step 5 — Report

Summarize concisely: tests added (file, name, what each guarantees), helpers
introduced/reused, hardening applied, exact verification commands + results,
baseline failures left untouched, and anything unverified labeled as such.
Leave changes uncommitted unless the user asks to commit; if committing,
follow the repo's commit style (e.g. `test(component): ...`), no AI
attribution.