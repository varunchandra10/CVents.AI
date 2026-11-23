// main.rs — CVents.AI
// Tauri v2 Desktop Shell Application Entry Point.
// Coordinates session token distribution and sidecar lifecycle watchdog.

#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod session;
mod sidecar;

use sidecar::SidecarWatchdog;
use std::path::PathBuf;
use std::sync::Arc;
use tauri::{Manager, WindowEvent};

pub struct AppState {
    pub session_token: String,
    pub watchdog: Arc<SidecarWatchdog>,
}

#[tauri::command]
fn get_session_token(state: tauri::State<AppState>) -> String {
    state.session_token.clone()
}

#[tauri::command]
fn get_backend_pid(state: tauri::State<AppState>) -> Option<u32> {
    state.watchdog.get_pid()
}

fn main() {
    let session_token = session::generate_session_token();
    let port = 8000;
    let watchdog = Arc::new(SidecarWatchdog::new(session_token.clone(), port));

    // Resolve workspace root directory (one level up from src-tauri)
    let workspace_root = std::env::current_dir()
        .map(|d| {
            if d.ends_with("src-tauri") {
                d.parent().unwrap().parent().unwrap().to_path_buf()
            } else if d.ends_with("desktop") {
                d.parent().unwrap().to_path_buf()
            } else {
                d
            }
        })
        .unwrap_or_else(|_| PathBuf::from("."));

    // Spawn sidecar process
    if let Err(e) = watchdog.spawn(&workspace_root) {
        eprintln!("[CVents Shell Error] Failed to start sidecar backend: {e}");
    }

    let watchdog_cleanup = Arc::clone(&watchdog);

    tauri::Builder::default()
        .manage(AppState {
            session_token,
            watchdog: Arc::clone(&watchdog),
        })
        .invoke_handler(tauri::generate_handler![get_session_token, get_backend_pid])
        .on_window_event(move |_window, event| {
            // Acceptance Gate 1.5: Closing the Tauri window kills the FastAPI process
            if let WindowEvent::Destroyed | WindowEvent::CloseRequested { .. } = event {
                eprintln!("[CVents Shell] Window closed. Triggering sidecar termination...");
                watchdog_cleanup.kill();
            }
        })
        .run(tauri::generate_context!())
        .expect("Error while running CVents.AI Tauri application");

    // Final safety cleanup on process exit
    watchdog.kill();
}
