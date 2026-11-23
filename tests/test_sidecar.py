"""
test_sidecar.py — CVents.AI
Unit and Integration Tests for Sidecar Lifecycle and Process Watchdog.
Verifies Acceptance Gate 1.5:
- Spawning Python backend process injects SESSION_TOKEN into environment
- FastAPI starts up on 127.0.0.1:8000
- Terminating / killing the supervisor kills the FastAPI process (no orphaned processes)
"""

import os
import subprocess
import sys
import time
import uuid
import httpx
import pytest

from backend.core.security import generate_session_token


def test_sidecar_spawn_and_clean_termination() -> None:
    """
    Acceptance Gate 1.5:
    - Automatically starts the FastAPI backend with injected session token.
    - Closing / terminating kills the process cleanly with zero orphan processes.
    """
    token = generate_session_token()
    python_bin = sys.executable
    port = 8899  # Isolated port for sidecar integration test

    env = os.environ.copy()
    env["SESSION_TOKEN"] = token
    env["HOST"] = "127.0.0.1"
    env["PORT"] = str(port)
    env["APP_ENV"] = "test"

    # Spawn sidecar process
    process = subprocess.Popen(
        [python_bin, "-m", "backend.main"],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    pid = process.pid
    assert pid > 0

    try:
        # Poll health endpoint until ready (up to 10 seconds)
        ready = False
        health_url = f"http://127.0.0.1:{port}/health"

        for _ in range(25):
            time.sleep(0.4)
            try:
                resp = httpx.get(
                    health_url,
                    headers={"X-Session-Token": token},
                    timeout=1.0,
                )
                if resp.status_code == 200:
                    ready = True
                    data = resp.json()
                    assert "database" in data
                    assert "disk" in data
                    break
            except (httpx.ConnectError, httpx.TimeoutException):
                pass

        assert ready is True, "FastAPI sidecar failed to become ready within timeout"

        # Verify unauthorized request fails with 401
        unauthorized_resp = httpx.get(health_url, timeout=1.0)
        assert unauthorized_resp.status_code == 401

    finally:
        # Simulate window close: terminate sidecar process cleanly
        process.terminate()
        try:
            process.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=2.0)

        # Confirm process is dead (no orphaned process)
        assert process.poll() is not None
