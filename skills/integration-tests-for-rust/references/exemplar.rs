//! Exemplar: integration test of a CLI that detaches a daemon.
//!
//! This is the target shape, taken from a reviewed-and-hardened real test.
//! Adapt names, helpers, and utilities to the repo you are working in —
//! reuse its own testing/runtime helpers instead of copying these verbatim.
//! Key shapes to preserve: kill-on-drop guard, bounded polls with backoff,
//! one deadline mechanism per wait, context on every fallible step, strong
//! assertions with messages, platform-gated identity check.

mod start {
    use std::path::Path;
    use std::time::Duration;

    use anyhow::{Context, Result, bail};
    use nix::sys::signal::{Signal, kill};
    use nix::unistd::Pid;
    use tokio::time::{Instant, sleep};

    use kusanagi::cli::component::{ComponentType, RemoteArgs};
    use kusanagi::net::Address;
    use kusanagi::net::testing::free_address;
    use kusanagi::payloads::Command;
    use kusanagi::runtime::{PidFile, StopOutcome, inspect_process, is_running, terminate};

    /// How long the daemon may take to answer its first command.
    const READY_TIMEOUT: Duration = Duration::from_secs(10);

    /// How long the start command may take to detach the daemon and exit.
    const START_COMMAND_TIMEOUT: Duration = Duration::from_secs(10);

    /// Pause between polls of the start command, PID file and readiness ping.
    const POLL_INTERVAL: Duration = Duration::from_millis(100);

    /// Kills the daemon on *any* exit path, including a failed assertion,
    /// so a broken test never leaks a process that holds ports.
    struct DaemonGuard {
        daemon: Option<Pid>,
    }

    impl Drop for DaemonGuard {
        fn drop(&mut self) {
            if let Some(pid) = self.daemon {
                let _ = kill(pid, Signal::SIGKILL);
            }
        }
    }

    /// Runs `kusanagi discovery start` in the background, as the CLI does.
    fn spawn_discovery_start(
        address: &Address,
        mappings: &Address,
        pid_file: &Path,
        log_file: &Path,
    ) -> Result<std::process::Child> {
        std::process::Command::new(env!("CARGO_BIN_EXE_kusanagi"))
            .args(["--log-file", log_file.to_str().unwrap()])
            .args(["discovery", "start"])
            .args(["--address", &address.to_string()])
            .args(["--mappings-address", &mappings.to_string()])
            .args(["--pid-file", pid_file.to_str().unwrap()])
            .spawn()
            .context("failed to spawn `discovery start`")
    }

    /// Waits for the start command to exit, killing it if it hangs past `START_COMMAND_TIMEOUT`.
    async fn wait_for_start_command(mut start_command: std::process::Child) -> Result<()> {
        let deadline = Instant::now() + START_COMMAND_TIMEOUT;
        loop {
            if let Some(exit) = start_command
                .try_wait()
                .context("failed to poll `discovery start`")?
            {
                anyhow::ensure!(exit.success(), "`discovery start` failed: {exit}");
                return Ok(());
            }
            if Instant::now() >= deadline {
                let _ = start_command.kill();
                let _ = start_command.wait();
                bail!("`discovery start` did not exit within {START_COMMAND_TIMEOUT:?}");
            }
            sleep(POLL_INTERVAL).await;
        }
    }

    /// Waits for the daemon to write its PID file, or fails at the deadline.
    async fn wait_for_pid_file(path: &Path, deadline: Instant) -> Result<Pid> {
        loop {
            match PidFile::read(path) {
                Ok(pid) => return Ok(pid),
                Err(_) if Instant::now() < deadline => sleep(POLL_INTERVAL).await,
                Err(error) => bail!("no PID file within {READY_TIMEOUT:?}: {error}"),
            }
        }
    }

    /// Pings the component until it answers, failing once `deadline` passes.
    async fn wait_until_ready(remote: &RemoteArgs, deadline: Instant) -> Result<serde_json::Value> {
        loop {
            match remote.execute(&Command::new("ping", "framework")).await {
                Ok(reply) => {
                    return Ok(reply
                        .context("the ping reply carried no value")?
                        .as_value()
                        .context("the ping reply was bytes, not JSON")?
                        .clone());
                }
                Err(_) if Instant::now() < deadline => sleep(POLL_INTERVAL).await,
                Err(error) => bail!("daemon never ready: {error:#}"),
            }
        }
    }

    #[tokio::test]
    async fn discovery_start_launches_the_daemon_and_writes_the_pid_file() -> Result<()> {
        // Arrange
        let dir = tempfile::tempdir()?;
        let pid_file = dir.path().join("discovery.pid");
        let log_file = dir.path().join("discovery.log");
        // `free_address` hands out ports no other test in this run got
        let (address, mappings) = (free_address(), free_address());
        let remote = RemoteArgs {
            address: address.clone(),
            timeout: 500,
        };
        let mut guard = DaemonGuard { daemon: None };

        let start_command = spawn_discovery_start(&address, &mappings, &pid_file, &log_file)?;

        // Act
        // The start command writes no PID file: it exits as soon as the
        // daemon, which owns the file, survives its startup grace
        wait_for_start_command(start_command).await?;
        let deadline = Instant::now() + READY_TIMEOUT;
        let pid = wait_for_pid_file(&pid_file, deadline).await?;
        guard.daemon = Some(pid); // from here on, cleanup runs even on panic
        let ping_reply = wait_until_ready(&remote, deadline).await?;

        // Assert
        assert!(is_running(pid), "the daemon is not running");
        assert_eq!(
            ping_reply.get("component").and_then(|c| c.as_str()),
            Some("discovery"),
            "unexpected ping reply: {ping_reply}"
        );
        // On Linux, verify the PID belongs to our daemon, not a reused one
        if cfg!(target_os = "linux") {
            let info = inspect_process(pid).context("failed to inspect the daemon")?;
            ComponentType::Discovery
                .ensure_started_by(&info.args)
                .context("the PID is not the discovery daemon")?;
        }
        assert!(
            std::fs::metadata(&log_file).is_ok_and(|m| m.len() > 0),
            "the daemon wrote nothing to its log file"
        );

        // Cleanup
        // SIGTERM directly: the identity guard of `stop` reads /proc, which
        // only Linux has; the daemon must still exit and remove its PID file
        let outcome = terminate(pid, Duration::from_secs(5))
            .await
            .context("failed to terminate the daemon")?;
        guard.daemon = None; // stopped cleanly; nothing left for the guard to kill

        assert_eq!(outcome, StopOutcome::Terminated);
        assert!(!pid_file.exists(), "the daemon removed its PID file");
        Ok(())
    }
}