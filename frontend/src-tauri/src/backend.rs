use anyhow::{anyhow, Context, Result};
use std::fs::{create_dir_all, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::Mutex;
use std::time::Duration;
use tauri::async_runtime::Receiver;
use tauri::path::BaseDirectory;
use tauri::{AppHandle, Manager};
use tauri_plugin_shell::process::{CommandChild, CommandEvent};
use tauri_plugin_shell::ShellExt;

#[cfg(windows)]
use std::os::windows::process::CommandExt;

/// Backend process manager
pub struct BackendManager {
    processes: Mutex<Vec<CommandChild>>,
    backend_path: PathBuf,
    log_dir: PathBuf,
    app: AppHandle,
}

const MAIN_MODULE: &str = "histock.server.main";
const EXIT_COMMAND: &[u8] = b"__EXIT__\n";
const GRACEFUL_TIMEOUT_SECS: u64 = 3;
const DEFAULT_DESKTOP_API_HOST: &str = "127.0.0.1";
const DEFAULT_DESKTOP_API_PORT: &str = "18080";

impl BackendManager {
    fn wait_until_terminated(mut rx: Receiver<CommandEvent>) {
        while let Some(event) = rx.blocking_recv() {
            if matches!(event, CommandEvent::Terminated(_)) {
                break;
            }
        }
    }

    fn kill_descendants_best_effort(&self, parent_pid: u32) {
        let pid_str = parent_pid.to_string();

        #[cfg(windows)]
        {
            // On Windows, use taskkill to forcefully terminate the process tree
            // /F = Force
            // /T = Tree (child processes)
            // /PID = Process ID
            log::info!("Issued taskkill for descendants of {}", parent_pid);
            // We use std::process::Command directly to avoid needing to configure permissions for taskkill
            if let Err(e) = std::process::Command::new("taskkill")
                .args(["/F", "/T", "/PID", &pid_str])
                .creation_flags(0x08000000) // CREATE_NO_WINDOW
                .output()
            {
                log::error!("Failed to execute taskkill: {}", e);
            }
        }

        #[cfg(not(windows))]
        {
            // Try to kill all descendants of the given PID (macOS/Linux)
            // This is best-effort and ignores errors on platforms without `pkill`.
            // First, send SIGINT (Ctrl+C equivalent) and wait up to 5 seconds.
            // If processes are still running, escalate to SIGKILL.

            // Send SIGINT (Ctrl+C equivalent)
            if let Ok((_rx, _child)) = self
                .app
                .shell()
                .command("pkill")
                .args(["-INT", "-P", &pid_str])
                .spawn()
            {
                log::info!(
                    "Issued SIGINT (Ctrl+C) pkill for descendants of {}",
                    parent_pid
                );
            }

            // Wait up to 3 seconds for graceful termination
            std::thread::sleep(Duration::from_secs(3));

            // Escalate to SIGKILL if processes are still running
            if let Ok((_rx, _child)) = self
                .app
                .shell()
                .command("pkill")
                .args(["-KILL", "-P", &pid_str])
                .spawn()
            {
                log::info!(
                    "Issued SIGKILL (forceful) pkill for descendants of {}",
                    parent_pid
                );
            }
        }
    }

    fn spawn_backend_process(&self) -> Result<(Receiver<CommandEvent>, CommandChild)> {
        let api_host = std::env::var("HISTOCK_DESKTOP_API_HOST")
            .or_else(|_| std::env::var("API_HOST"))
            .unwrap_or_else(|_| DEFAULT_DESKTOP_API_HOST.to_string());
        let api_port = std::env::var("HISTOCK_DESKTOP_API_PORT")
            .or_else(|_| std::env::var("API_PORT"))
            .unwrap_or_else(|_| DEFAULT_DESKTOP_API_PORT.to_string());

        log::info!(
            "Command: API_HOST={} API_PORT={} uv run -m {}",
            api_host,
            api_port,
            MAIN_MODULE
        );

        self.kill_stale_backend_on_port_best_effort(&api_port);

        let sidecar_command = self
            .app
            .shell()
            .sidecar("uv")
            .context("Failed to create uv sidecar command")?
            .args(["run", "-m", MAIN_MODULE])
            .env("API_HOST", api_host)
            .env("API_PORT", api_port)
            .env("APP_ENVIRONMENT", "desktop")
            .current_dir(&self.backend_path);

        sidecar_command
            .spawn()
            .context("Failed to spawn backend process")
    }

    fn kill_stale_backend_on_port_best_effort(&self, api_port: &str) {
        #[cfg(not(windows))]
        {
            let pattern = format!("{}|API_PORT={}", MAIN_MODULE, api_port);
            if let Ok((_rx, _child)) = self
                .app
                .shell()
                .command("pkill")
                .args(["-f", &pattern])
                .spawn()
            {
                log::info!("Issued best-effort stale backend cleanup for {}", pattern);
                std::thread::sleep(Duration::from_secs(1));
            }
        }
    }

    fn request_graceful_then_kill(&self, mut process: CommandChild) {
        let pid = process.pid();
        log::info!("Requesting graceful shutdown for process {}", pid);

        if let Err(err) = process.write(EXIT_COMMAND) {
            log::warn!(
                "Failed to send shutdown command to process {}: {}",
                pid,
                err
            );
        } else {
            log::info!("Exit command written to process {}", pid);
        }

        std::thread::sleep(Duration::from_secs(GRACEFUL_TIMEOUT_SECS));

        log::info!("Sending forceful shutdown to process {}", pid);
        self.kill_descendants_best_effort(pid);

        if let Err(err) = process.kill() {
            log::error!("Failed to kill process {}: {}", pid, err);
        } else {
            log::info!("Force kill signal sent to process {}", pid);
        }
    }

    fn backend_path_from_env() -> Option<PathBuf> {
        std::env::var("HISTOCK_BACKEND_PATH")
            .ok()
            .map(|value| PathBuf::from(value.trim()))
            .filter(|path| !path.as_os_str().is_empty())
    }

    fn backend_path_from_resources(app: &AppHandle) -> Option<PathBuf> {
        app.path()
            .resolve(".", BaseDirectory::Resource)
            .map(|resource_root| resource_root.join("backend"))
            .inspect_err(|err| log::info!("Resource backend path unavailable: {err:#}"))
            .ok()
    }

    fn backend_path_from_source() -> PathBuf {
        Path::new(env!("CARGO_MANIFEST_DIR")).join("../../python")
    }

    fn resolve_backend_path(app: &AppHandle) -> Result<PathBuf> {
        let candidates = [
            Self::backend_path_from_env(),
            Self::backend_path_from_resources(app),
            Some(Self::backend_path_from_source()),
        ];

        for candidate in candidates.into_iter().flatten() {
            if candidate.exists() {
                return candidate.canonicalize().with_context(|| {
                    format!("Failed to canonicalize backend path: {candidate:?}")
                });
            }
        }

        Err(anyhow!(
            "Backend directory not found. Set HISTOCK_BACKEND_PATH to the python backend root."
        ))
    }

    pub fn new(app: AppHandle) -> Result<Self> {
        let backend_path = Self::resolve_backend_path(&app)?;
        let log_dir = app
            .path()
            .app_log_dir()
            .context("Failed to get log directory")?
            .join("backend");

        create_dir_all(&log_dir).context("Failed to create log directory")?;

        log::info!("Backend path: {:?}", backend_path);
        log::info!("Log directory: {:?}", log_dir);

        Ok(Self {
            processes: Mutex::new(Vec::new()),
            backend_path,
            log_dir,
            app,
        })
    }

    fn pypi_index_url() -> Option<String> {
        if let Ok(index_url) = std::env::var("HISTOCK_PYPI_INDEX_URL") {
            let trimmed = index_url.trim();
            if !trimmed.is_empty() {
                return Some(trimmed.to_string());
            }
        }

        let use_cn_mirror = std::env::var("HISTOCK_USE_CN_PYPI_MIRROR")
            .map(|value| matches!(value.to_lowercase().as_str(), "1" | "true" | "yes" | "on"))
            .unwrap_or(false);

        if use_cn_mirror {
            Some("https://mirrors.aliyun.com/pypi/simple/".to_string())
        } else {
            None
        }
    }

    fn install_dependencies(&self) -> Result<()> {
        let mut args = vec!["sync", "--frozen"];
        let index_url: String;
        if let Some(configured_index_url) = Self::pypi_index_url() {
            index_url = configured_index_url;
            args.push("--index-url");
            args.push(&index_url);
        }

        log::info!("Running: uv {}", args.join(" "));

        let sidecar_command = self
            .app
            .shell()
            .sidecar("uv")
            .context("Failed to create uv sidecar command")?
            .args(&args)
            .current_dir(&self.backend_path);

        let (rx, _child) = sidecar_command.spawn().context("Failed to spawn uv sync")?;
        Self::wait_until_terminated(rx);

        log::info!("✓ Dependencies installed/verified");
        Ok(())
    }

    pub fn start_all(&self) -> Result<()> {
        self.install_dependencies()?;

        let mut processes = self.processes.lock().unwrap();

        match self.spawn_backend_process() {
            Ok((rx, child)) => {
                self.stream_backend_logs(rx);
                log::info!("Process {} added to process list", child.pid());
                processes.push(child);
            }
            Err(e) => log::error!("Failed to start backend server: {}", e),
        }

        Ok(())
    }

    /// Stop all backend processes
    pub fn stop_all(&self) {
        let mut processes = self.processes.lock().unwrap();
        for process in processes.drain(..) {
            self.request_graceful_then_kill(process);
        }
    }

    fn stream_backend_logs(&self, rx: Receiver<CommandEvent>) {
        let log_path = self.log_dir.join("backend.log");
        std::thread::spawn(move || Self::stream_to_file(rx, log_path));
    }

    fn stream_to_file(mut rx: Receiver<CommandEvent>, log_path: PathBuf) {
        let mut file = match OpenOptions::new().create(true).append(true).open(&log_path) {
            Ok(file) => file,
            Err(err) => {
                log::error!("Failed to open backend log file {:?}: {}", log_path, err);
                return;
            }
        };

        while let Some(event) = rx.blocking_recv() {
            match event {
                CommandEvent::Stdout(line) | CommandEvent::Stderr(line) => {
                    let text = String::from_utf8_lossy(&line);
                    if let Err(err) = writeln!(file, "{}", text.trim_end_matches('\n')) {
                        log::error!("Failed to write backend log line: {}", err);
                        break;
                    }
                }
                CommandEvent::Error(err) => {
                    log::error!("Backend process error: {}", err);
                    break;
                }
                CommandEvent::Terminated(payload) => {
                    log::info!(
                        "Backend process terminated (code: {:?}, signal: {:?})",
                        payload.code,
                        payload.signal
                    );
                    break;
                }
                _ => {}
            }
        }
    }
}

impl Drop for BackendManager {
    fn drop(&mut self) {
        self.stop_all();
    }
}
