// sidecar.rs — CVents.AI
// Subprocess Supervisor & Watchdog for Local Python FastAPI Monolith.
// Spawns FastAPI on 127.0.0.1 on launch, monitors its PID, and kills it cleanly on exit.

use std::path::{Path, PathBuf};
use std::process::{Child, Command};
use std::sync::{Arc, Mutex};
use std::time::Duration;

#[derive(Clone)]
pub struct SidecarWatchdog {
    child: Arc<Mutex<Option<Child>>>,
    session_token: String,
    port: u16,
}

impl SidecarWatchdog {
    pub fn new(session_token: String, port: u16) -> Self {
        Self {
            child: Arc::new(Mutex::new(None)),
            session_token,
            port,
        }
    }

    /// Resolves the python executable path (standalone sidecar binary, virtualenv, or system).
    fn find_python_executable(&self, workspace_root: &Path) -> PathBuf {
        let candidates = [
            workspace_root.join("bin").join("careerforge-backend.exe"),
            workspace_root.join("bin").join("backend.exe"),
            workspace_root.join(".venv").join("Scripts").join("python.exe"),
            workspace_root.join("venv").join("Scripts").join("python.exe"),
            workspace_root.join(".venv").join("bin").join("python"),
            workspace_root.join("venv").join("bin").join("python"),
        ];

        for path in &candidates {
            if path.exists() {
                return path.clone();
            }
        }

        // Fall back to system python
        PathBuf::from("python")
    }

    /// Spawns the FastAPI backend sidecar process with strict localhost binding
    /// and session token environment variable injection.
    pub fn spawn(&self, workspace_root: &Path) -> Result<u32, String> {
        let python = self.find_python_executable(workspace_root);
        eprintln!("[Sidecar Watchdog] Launching Python backend using: {:?}", python);

        // Detect if executable is a standalone pre-compiled binary (PyInstaller/binary distribution)
        // or a python interpreter that requires `-m backend.main`.
        let is_standalone_binary = {
            let file_name = python
                .file_name()
                .and_then(|n| n.to_str())
                .unwrap_or("")
                .to_lowercase();
            file_name == "careerforge-backend.exe"
                || file_name == "backend.exe"
                || file_name == "careerforge-backend"
                || file_name == "backend"
        };

        let mut cmd = Command::new(&python);
        if !is_standalone_binary {
            cmd.arg("-m").arg("backend.main");
        }
        cmd.current_dir(workspace_root)
            .env("SESSION_TOKEN", &self.session_token)
            .env("HOST", "127.0.0.1")
            .env("PORT", self.port.to_string())
            .env("APP_ENV", "production");

        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            // CREATE_NO_WINDOW: 0x08000000 to keep the sidecar running quietly in background
            const CREATE_NO_WINDOW: u32 = 0x08000000;
            cmd.creation_flags(CREATE_NO_WINDOW);
        }

        let child = cmd
            .spawn()
            .map_err(|e| format!("Failed to spawn Python sidecar: {e}"))?;

        let pid = child.id();
        eprintln!("[Sidecar Watchdog] Python backend spawned successfully (PID: {pid})");

        let mut lock = self.child.lock().unwrap();
        *lock = Some(child);

        Ok(pid)
    }

    /// Terminates the FastAPI sidecar process cleanly.
    /// Acceptance Gate 1.5: Closing the Tauri window kills the FastAPI process (no orphans).
    pub fn kill(&self) {
        let mut lock = self.child.lock().unwrap();
        if let Some(mut child) = lock.take() {
            let pid = child.id();
            eprintln!("[Sidecar Watchdog] Terminating Python backend (PID: {pid})...");
            let _ = child.kill();
            let _ = child.wait();
            eprintln!("[Sidecar Watchdog] Python backend process {pid} terminated cleanly.");
        }
    }

    /// Returns the active child PID if currently running.
    pub fn get_pid(&self) -> Option<u32> {
        let lock = self.child.lock().unwrap();
        lock.as_ref().map(|c| c.id())
    }

    /// Polls http://127.0.0.1:{port}/health until ready or timeout.
    pub async fn wait_for_ready(&self, timeout_secs: u64) -> bool {
        let client = reqwest::Client::builder()
            .timeout(Duration::from_millis(500))
            .build()
            .unwrap();

        let health_url = format!("http://127.0.0.1:{}/health", self.port);
        let start = std::time::Instant::now();

        while start.elapsed().as_secs() < timeout_secs {
            let resp = client
                .get(&health_url)
                .header("X-Session-Token", &self.session_token)
                .send()
                .await;

            if let Ok(res) = resp {
                if res.status().is_success() {
                    eprintln!("[Sidecar Watchdog] Backend health check verified ready.");
                    return true;
                }
            }
            tokio::time::sleep(Duration::from_millis(250)).await;
        }

        false
    }
}

impl Drop for SidecarWatchdog {
    fn drop(&mut self) {
        self.kill();
    }
}
