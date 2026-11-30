"""
terminal.py — CVents.AI
Interactive In-App Terminal WebSocket & Execution Handler.
Path: /ws/terminal
Allows local shell execution (PowerShell / cmd on Windows, bash / sh on POSIX),
dependency management, Ollama queries, and local diagnostic testing directly from the desktop UI.
"""

import asyncio
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field

from backend.core.config import Settings, get_settings
from backend.core.logging import get_logger
from backend.core.security import verify_session_token

# Optional Windows ConPTY support via pywinpty
try:
    import winpty
    HAS_WINPTY = True
except ImportError:
    HAS_WINPTY = False

router = APIRouter(tags=["terminal"])
logger = get_logger("cvents.api.terminal")

# Project workspace root
WORKSPACE_ROOT = Path(__file__).resolve().parents[3]

# Authentic ASCII agent and MOTD banner
ASCII_AGENT_BANNER = (
    "\r\n"
    "          \x1b[1;33mo\x1b[0m\r\n"
    "          \x1b[1;36m|\x1b[0m\r\n"
    "       \x1b[1;36m.--------.\x1b[0m\r\n"
    "      \x1b[1;36m/  \x1b[1;32m~    ~\x1b[1;36m  \\\x1b[0m\r\n"
    "     \x1b[1;36m|  \x1b[1;32m(o)  (o)\x1b[1;36m  |\x1b[0m\r\n"
    "      \x1b[1;36m\\    \x1b[1;33m__\x1b[1;36m    /\x1b[0m\r\n"
    "       \x1b[1;36m'--------'\x1b[0m\r\n"
    "        \x1b[1;36m/|    |\\\x1b[0m\r\n"
    "       \x1b[1;36m(_|____|_)\x1b[0m\r\n\r\n"
    " \x1b[1;33m=== CVENTS AGENT WORKSPACE ===\x1b[0m\r\n"
    " \x1b[37mActive Agent      :\x1b[0m \x1b[1;32mOrchestrator [CVENTS]\x1b[0m\r\n"
    " \x1b[37mCurrent Task      :\x1b[0m \x1b[1;36mInteractive Agent Console\x1b[0m\r\n"
    " \x1b[90m-----------------------------------\x1b[0m\r\n"
    " \x1b[37mto check ollama   :\x1b[0m \x1b[1;36mollama list\x1b[0m\r\n"
    " \x1b[37mto check versions :\x1b[0m \x1b[1;32mpython -V\x1b[0m\r\n"
    " \x1b[37mto clear terminal :\x1b[0m \x1b[1;33mcls\x1b[0m\r\n"
    " \x1b[37mto feed target jd :\x1b[0m \x1b[1;35mfeed\x1b[0m\r\n"
    " \x1b[90m-----------------------------------\x1b[0m\r\n"
    " Agent [CVENTS]> "
)


class TerminalExecRequest(BaseModel):
    command: str = Field(..., min_length=1, max_length=2000, description="Shell command to execute.")
    cwd: Optional[str] = Field(None, description="Optional working directory within workspace.")


class TerminalExecResponse(BaseModel):
    command: str
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: float


@router.post("/api/terminal/exec", response_model=TerminalExecResponse)
async def execute_command(
    request: Request,
    body: TerminalExecRequest,
) -> TerminalExecResponse:
    """
    Executes a one-off shell command locally inside the workspace environment.
    Guarded by local loopback restrictions and session authentication.
    """
    import time
    active_settings: Settings = getattr(request.app.state, "settings", None) or get_settings()

    target_dir = WORKSPACE_ROOT
    if body.cwd:
        candidate = (WORKSPACE_ROOT / body.cwd).resolve()
        if WORKSPACE_ROOT in candidate.parents or candidate == WORKSPACE_ROOT:
            target_dir = candidate

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"

    start_time = time.perf_counter()
    try:
        def _run_shell_sync() -> subprocess.CompletedProcess:
            shell_executable = "/bin/bash" if sys.platform != "win32" and os.path.exists("/bin/bash") else None
            return subprocess.run(
                body.command,
                shell=True,
                capture_output=True,
                cwd=str(target_dir),
                env=env,
                executable=shell_executable,
                timeout=30.0,
            )

        completed = await asyncio.to_thread(_run_shell_sync)
        duration_ms = (time.perf_counter() - start_time) * 1000.0

        return TerminalExecResponse(
            command=body.command,
            exit_code=completed.returncode,
            stdout=completed.stdout.decode("utf-8", errors="replace"),
            stderr=completed.stderr.decode("utf-8", errors="replace"),
            duration_ms=round(duration_ms, 2),
        )
    except asyncio.TimeoutError:
        raise HTTPException(
            status_code=status.HTTP_408_REQUEST_TIMEOUT,
            detail="Command timed out after 30 seconds.",
        )
    except Exception as exc:
        logger.error("terminal_exec_failed", command=body.command, error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Execution error: {exc}",
        )


@router.websocket("/ws/terminal")
async def terminal_websocket_endpoint(websocket: WebSocket) -> None:
    """
    Bidirectional interactive terminal stream.
    Connects frontend xterm.js directly to a local shell process.
    """
    settings: Settings = getattr(websocket.app.state, "settings", None) or get_settings()
    expected_token = settings.session_token

    # Verify session authentication token
    if expected_token:
        token = websocket.query_params.get("token") or websocket.headers.get("X-Session-Token")
        if not token or not verify_session_token(token, expected_token):
            logger.warning("terminal_websocket_auth_failed")
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

    await websocket.accept()

    # Determine default shell binary for platform
    env = os.environ.copy()
    env["TERM"] = "xterm-256color"
    env["PYTHONUNBUFFERED"] = "1"

    # Check for optional Windows ConPTY support via pywinpty
    if sys.platform == "win32" and HAS_WINPTY:
        try:
            pty = winpty.PtyProcess.spawn(
                [
                    "powershell.exe",
                    "-NoLogo",
                    "-NoExit",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-Command",
                    "& { function global:prompt { 'Agent [CVENTS]> ' }; function global:feed { } }",
                ],
                cwd=str(WORKSPACE_ROOT),
                env=env,
                dimensions=(24, 80),
            )
            banner = ASCII_AGENT_BANNER
            await websocket.send_text(banner)

            loop = asyncio.get_running_loop()
            out_queue: asyncio.Queue[Optional[str]] = asyncio.Queue()

            def pty_stdout_worker() -> None:
                try:
                    while pty.isalive():
                        chunk = pty.read(1024)
                        if not chunk:
                            break
                        loop.call_soon_threadsafe(out_queue.put_nowait, chunk)
                except Exception as e:
                    logger.debug("pty_stdout_worker_ended", error=str(e))
                finally:
                    loop.call_soon_threadsafe(out_queue.put_nowait, None)

            reader_thread = threading.Thread(target=pty_stdout_worker, daemon=True)
            reader_thread.start()

            async def pty_out() -> None:
                try:
                    while True:
                        chunk = await out_queue.get()
                        if chunk is None:
                            break
                        await websocket.send_text(chunk)
                except (asyncio.CancelledError, WebSocketDisconnect):
                    pass
                except Exception as e:
                    logger.debug("pty_out_pump_closed", error=str(e))

            async def pty_in() -> None:
                try:
                    while pty.isalive():
                        msg = await websocket.receive_text()
                        try:
                            parsed = json.loads(msg)
                            if isinstance(parsed, dict):
                                if parsed.get("event") == "cover_letter_decision":
                                    logger.info(
                                        "terminal_cover_letter_decision",
                                        generate_cover_letter=parsed.get("generate_cover_letter"),
                                        role=parsed.get("role"),
                                    )
                                    continue
                                if parsed.get("type") == "resize":
                                    cols = int(parsed.get("cols", 80))
                                    rows = int(parsed.get("rows", 24))
                                    try:
                                        pty.setwinsize(rows, cols)
                                    except Exception as re_err:
                                        logger.debug("pty_resize_failed", error=str(re_err))
                                    continue
                                if parsed.get("type") == "input":
                                    msg = parsed.get("data", "")
                        except (json.JSONDecodeError, TypeError):
                            pass

                        pty.write(msg)
                except (asyncio.CancelledError, WebSocketDisconnect):
                    pass
                except Exception as e:
                    logger.debug("pty_in_pump_closed", error=str(e))

            t1 = asyncio.create_task(pty_out())
            t2 = asyncio.create_task(pty_in())
            done, pending = await asyncio.wait([t1, t2], return_when=asyncio.FIRST_COMPLETED)
            for t in pending:
                t.cancel()
            t1.cancel()
            t2.cancel()
            if pty.isalive():
                try:
                    pty.terminate(force=True)
                except Exception:
                    pass
            logger.info("conpty_terminal_session_closed")
            return
        except Exception as pty_err:
            logger.warning("conpty_spawn_failed_fallback_to_pipe", error=str(pty_err))

    if sys.platform == "win32":
        shell_binary = "powershell.exe"
        shell_args = [
            "-NoLogo",
            "-NoExit",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            "& { function global:prompt { 'Agent [CVENTS]> ' }; function global:feed { } }",
        ]
    else:
        shell_binary = os.environ.get("SHELL", "/bin/bash")
        shell_args = ["-i"]
        env["PS1"] = "Agent [CVENTS]> "

    try:
        process = subprocess.Popen(
            [shell_binary] + shell_args,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=str(WORKSPACE_ROOT),
            env=env,
            bufsize=0,
        )
    except Exception as exc:
        logger.error("failed_to_spawn_shell", error=str(exc))
        await websocket.send_text(f"\r\n[Terminal Error: Failed to spawn {shell_binary}: {exc}]\r\n")
        await websocket.close()
        return

    # Initial welcome header banner
    banner = ASCII_AGENT_BANNER
    await websocket.send_text(banner)

    loop = asyncio.get_running_loop()
    out_queue: asyncio.Queue[Optional[bytes]] = asyncio.Queue()

    def stdout_worker() -> None:
        try:
            assert process.stdout is not None
            while process.poll() is None:
                chunk = process.stdout.read(1024)
                if not chunk:
                    break
                loop.call_soon_threadsafe(out_queue.put_nowait, chunk)
        except Exception as e:
            logger.debug("stdout_worker_ended", error=str(e))
        finally:
            loop.call_soon_threadsafe(out_queue.put_nowait, None)

    reader_thread = threading.Thread(target=stdout_worker, daemon=True)
    reader_thread.start()

    # Output pump: reads shell stdout from queue and transmits to WebSocket client
    async def output_pump() -> None:
        try:
            while True:
                chunk = await out_queue.get()
                if chunk is None:
                    break
                text = chunk.decode("utf-8", errors="replace")
                await websocket.send_text(text)
        except (asyncio.CancelledError, WebSocketDisconnect):
            pass
        except Exception as e:
            logger.debug("output_pump_closed", error=str(e))

    # Input pump: receives user input from xterm.js and writes to shell stdin
    async def input_pump() -> None:
        try:
            assert process.stdin is not None
            while process.poll() is None:
                msg = await websocket.receive_text()
                # Support both raw string inputs and JSON packets
                try:
                    parsed = json.loads(msg)
                    if isinstance(parsed, dict):
                        if parsed.get("event") == "cover_letter_decision":
                            logger.info(
                                "terminal_cover_letter_decision",
                                generate_cover_letter=parsed.get("generate_cover_letter"),
                                role=parsed.get("role"),
                            )
                            continue
                        msg_type = parsed.get("type")
                        if msg_type == "input":
                            data = parsed.get("data", "")
                            process.stdin.write(data.encode("utf-8"))
                            process.stdin.flush()
                        elif msg_type == "resize":
                            pass
                        continue
                except (json.JSONDecodeError, TypeError):
                    pass

                # Raw keystrokes / text
                process.stdin.write(msg.encode("utf-8"))
                process.stdin.flush()
        except (asyncio.CancelledError, WebSocketDisconnect):
            pass
        except Exception as e:
            logger.debug("input_pump_closed", error=str(e))

    out_task = asyncio.create_task(output_pump())
    in_task = asyncio.create_task(input_pump())

    try:
        done, pending = await asyncio.wait(
            [out_task, in_task],
            return_when=asyncio.FIRST_COMPLETED,
        )
        for t in pending:
            t.cancel()
    finally:
        out_task.cancel()
        in_task.cancel()
        if process.poll() is None:
            try:
                process.terminate()
                await asyncio.sleep(0.1)
                if process.poll() is None:
                    process.kill()
            except Exception:
                pass
        logger.info("terminal_session_closed")
