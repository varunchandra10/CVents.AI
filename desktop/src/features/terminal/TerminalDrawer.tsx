import { FC, useEffect, useRef, useState } from "react";
import { Terminal } from "@xterm/xterm";
import { FitAddon } from "@xterm/addon-fit";
import "@xterm/xterm/css/xterm.css";
import { getSessionToken, WS_BASE_URL } from "../../api/client";

export interface PendingTerminalJob {
  id: string;
  roleName: string;
  folderPath: string;
  projectCount: number;
  rawText?: string;
}

interface TerminalDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  folderPath?: string;
  projectCount?: number;
  pendingJob?: PendingTerminalJob | null;
  onDecision?: (generateCoverLetter: boolean) => void;
}

function extractRoleFromJdText(rawText: string): string {
  const lines = rawText.split("\n").map((l) => l.trim()).filter(Boolean);
  for (const line of lines.slice(0, 15)) {
    if (/role:|title:|position:/i.test(line)) {
      return line.replace(/role:|title:|position:/i, "").trim();
    }
  }
  for (const line of lines.slice(0, 15)) {
    if (
      /software engineer|cloud engineer|devops|architect|full stack|backend|frontend|data engineer|systems engineer|ml engineer|ai engineer|researcher/i.test(
        line
      )
    ) {
      return line.slice(0, 50).trim();
    }
  }
  return lines[0]?.slice(0, 40) || "Senior Systems & Software Engineer";
}

function isCancelInput(raw: string): boolean {
  const s = raw.trim().toLowerCase();
  const cancelTokens = [
    ":cancel",
    ":cancle",
    "cancel",
    "cancle",
    ":abort",
    "abort",
    ":quit",
    "quit",
    ":exit",
    "exit",
    ":q",
    "q",
    "/cancel",
    "/cancle",
    "/abort",
  ];
  if (cancelTokens.includes(s)) return true;
  for (const token of cancelTokens) {
    if (s.endsWith(token)) return true;
  }
  return false;
}

export const TerminalDrawer: FC<TerminalDrawerProps> = ({
  isOpen,
  onClose,
  folderPath: _folderPath = "./projects/",
  projectCount = 4,
  pendingJob,
  onDecision,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const terminalRef = useRef<Terminal | null>(null);
  const fitAddonRef = useRef<FitAddon | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  const pendingJobRef = useRef<PendingTerminalJob | null | undefined>(pendingJob);
  const onDecisionRef = useRef<((generateCoverLetter: boolean) => void) | undefined>(onDecision);
  const awaitingDecisionRef = useRef<boolean>(false);
  const lastPromptedJobId = useRef<string | null>(null);

  const isFeedingJdRef = useRef<boolean>(false);
  const jdBufferRef = useRef<string>("");
  const pastedJdTextRef = useRef<string>("");
  const detectedRoleRef = useRef<string>("");

  pendingJobRef.current = pendingJob;
  onDecisionRef.current = onDecision;

  const [isMaximized, setIsMaximized] = useState<boolean>(false);
  const [isFeedingState, setIsFeedingState] = useState<boolean>(false);
  const [connectionStatus, setConnectionStatus] = useState<
    "connecting" | "connected" | "disconnected" | "error"
  >("disconnected");

  const cancelJdIntake = () => {
    const term = terminalRef.current;
    isFeedingJdRef.current = false;
    setIsFeedingState(false);
    jdBufferRef.current = "";
    if (term) {
      term.write("\r\n\x1b[33m[!] Job description intake cancelled / aborted.\x1b[0m\r\n\r\nAgent [CVENTS]> ");
      term.focus();
    }
  };

  const handleIncomingJdText = (text: string) => {
    const term = terminalRef.current;
    if (!term) return;

    const clean = text.trim();
    if (!clean) return;

    if (!isFeedingJdRef.current) {
      isFeedingJdRef.current = true;
      setIsFeedingState(true);
      jdBufferRef.current = "";
      term.write(
        `\r\n\x1b[36m====================================================\x1b[0m\r\n` +
        `\x1b[1;33mCVENTS FACTORY: TARGET JOB DESCRIPTION INTAKE\x1b[0m\r\n` +
        `\x1b[37mCaptured Job Description from Clipboard...\x1b[0m\r\n` +
        `\x1b[36m====================================================\x1b[0m\r\n`
      );
    }

    jdBufferRef.current += (jdBufferRef.current ? "\n" : "") + clean;
    const lineCount = clean.split(/\r?\n/).filter(Boolean).length;
    term.write(
      `\r\n\x1b[32m[+] Received pasted JD (${lineCount} lines, ${clean.length} characters).\x1b[0m\r\n` +
      `\x1b[90mPress Enter to confirm and dispatch to factory, or type 'abort' to cancel\x1b[0m\r\n` +
      `\x1b[1;36mJD>>> \x1b[0m`
    );
  };

  const startJdFeedPrompt = () => {
    const term = terminalRef.current;
    if (!term) return;
    isFeedingJdRef.current = true;
    setIsFeedingState(true);
    jdBufferRef.current = "";
    term.write(
      `\r\n\x1b[36m====================================================\x1b[0m\r\n` +
      `\x1b[1;33mCVENTS FACTORY: TARGET JOB DESCRIPTION INTAKE\x1b[0m\r\n` +
      `\x1b[37mPaste your Job Description below (Ctrl+V / Paste button).\x1b[0m\r\n` +
      `\x1b[90m- Paste or type text, then press Enter or type ':submit' to confirm.\x1b[0m\r\n` +
      `\x1b[90m- Type 'abort', ':cancel', or click CANCEL to abort.\x1b[0m\r\n` +
      `\x1b[36m====================================================\x1b[0m\r\n` +
      `\x1b[1;36mJD>>> \x1b[0m`
    );
    term.focus();
  };

  const submitPastedJd = (rawText: string, term: Terminal) => {
    isFeedingJdRef.current = false;
    setIsFeedingState(false);
    const clean = rawText.trim();
    if (clean.length < 25) {
      term.write(
        `\r\n\x1b[31m[!] Job description text is too short (${clean.length} chars). Intake aborted.\x1b[0m\r\n\r\nAgent [CVENTS]> `
      );
      return;
    }

    const roleName = extractRoleFromJdText(clean);
    pastedJdTextRef.current = clean;
    detectedRoleRef.current = roleName;

    term.write(
      `\r\n\x1b[36m----------------------------------------------------\x1b[0m\r\n` +
      `\x1b[1;33mCVENTS FACTORY: NEW PIPELINE JOB TRIGGERED\x1b[0m\r\n` +
      `\x1b[37mAssigned Agent : \x1b[1;32mFeeder Bot -> Resume Synthesizer\x1b[0m\r\n` +
      `\x1b[37mTarget Task    : \x1b[1;36mResume Synthesis & Evidence Verification\x1b[0m\r\n` +
      `\x1b[37mTarget Role    : \x1b[1;33m${roleName}\x1b[0m\r\n` +
      `\x1b[37mActive Vault   : \x1b[90m${projectCount} Verified Projects Loaded\x1b[0m\r\n` +
      `\x1b[36m----------------------------------------------------\x1b[0m\r\n` +
      `\x1b[1;37mGenerate cover letter alongside resume? [y/N]: \x1b[0m`
    );
    awaitingDecisionRef.current = true;
  };

  const printPromptBanner = (job: PendingTerminalJob, term: Terminal) => {
    pastedJdTextRef.current = job.rawText || "";
    detectedRoleRef.current = job.roleName;

    term.write(
      `\r\n\x1b[36m----------------------------------------------------\x1b[0m\r\n` +
      `\x1b[1;33mCVENTS FACTORY: NEW PIPELINE JOB TRIGGERED\x1b[0m\r\n` +
      `\x1b[37mAssigned Agent : \x1b[1;32mFeeder Bot -> Resume Synthesizer\x1b[0m\r\n` +
      `\x1b[37mTarget Task    : \x1b[1;36mResume Synthesis & Evidence Verification\x1b[0m\r\n` +
      `\x1b[37mTarget Role    : \x1b[1;33m${job.roleName}\x1b[0m\r\n` +
      `\x1b[37mActive Vault   : \x1b[90m${job.projectCount} Verified Projects Loaded\x1b[0m\r\n` +
      `\x1b[36m----------------------------------------------------\x1b[0m\r\n` +
      `\x1b[1;37mGenerate cover letter alongside resume? [y/N]: \x1b[0m`
    );
    awaitingDecisionRef.current = true;
    lastPromptedJobId.current = job.id;
    setTimeout(() => {
      try {
        term.focus();
      } catch {
        // ignore
      }
    }, 50);
  };

  useEffect(() => {
    const handleTrigger = () => {
      setTimeout(() => {
        startJdFeedPrompt();
      }, 200);
    };
    window.addEventListener("trigger-terminal-feed", handleTrigger);
    return () => window.removeEventListener("trigger-terminal-feed", handleTrigger);
  }, []);

  // Initialize or re-init xterm.js instance when drawer opens
  useEffect(() => {
    if (!isOpen || !containerRef.current) return;

    // Create xterm instance with authentic pixelated font
    const term = new Terminal({
      cursorBlink: true,
      cursorStyle: "block",
      fontFamily: "'VT323', 'Silkscreen', 'Pixelify Sans', 'JetBrains Mono', monospace",
      fontSize: 15,
      lineHeight: 1.25,
      theme: {
        background: "#050811", // deep voxel dark
        foreground: "#cbd5e1", // slate-300
        cursor: "#38bdf8",     // sky-400
        selectionBackground: "#1e3a5f",
        black: "#0f172a",
        red: "#f43f5e",
        green: "#34d399",
        yellow: "#f59e0b",
        blue: "#38bdf8",
        magenta: "#c084fc",
        cyan: "#22d3ee",
        white: "#f8fafc",
        brightBlack: "#475569",
        brightRed: "#fb7185",
        brightGreen: "#4ade80",
        brightYellow: "#fbbf24",
        brightBlue: "#60a5fa",
        brightMagenta: "#e879f9",
        brightCyan: "#67e8f9",
        brightWhite: "#ffffff",
      },
    });

    const fitAddon = new FitAddon();
    term.loadAddon(fitAddon);

    term.open(containerRef.current);
    fitAddon.fit();

    terminalRef.current = term;
    fitAddonRef.current = fitAddon;

    // Attach custom keyboard handler for copy-paste and cancellation
    term.attachCustomKeyEventHandler((event: KeyboardEvent) => {
      // Ctrl+V or Cmd+V paste handling
      if (
        (event.ctrlKey || event.metaKey) &&
        (event.key === "v" || event.key === "V" || event.code === "KeyV")
      ) {
        if (event.type === "keydown") {
          navigator.clipboard
            .readText()
            .then((clipText) => {
              if (clipText) {
                handleIncomingJdText(clipText);
              }
            })
            .catch(() => {
              // fallback
            });
        }
        return false;
      }

      // Ctrl+C cancellation during intake mode
      if (
        (event.ctrlKey || event.metaKey) &&
        (event.key === "c" || event.key === "C" || event.code === "KeyC")
      ) {
        if (isFeedingJdRef.current && !term.hasSelection()) {
          cancelJdIntake();
          return false;
        }
      }

      // Escape key cancels intake mode
      if (event.key === "Escape") {
        if (isFeedingJdRef.current) {
          cancelJdIntake();
          return false;
        }
      }

      return true;
    });

    // Container DOM paste listener
    const handleContainerPaste = (e: ClipboardEvent) => {
      const clipText = e.clipboardData?.getData("text");
      if (clipText) {
        e.preventDefault();
        handleIncomingJdText(clipText);
      }
    };

    const container = containerRef.current;
    if (container) {
      container.addEventListener("paste", handleContainerPaste);
    }

    // Factory Generation Progress & Result Listeners
    const handleGenStarted = (e: any) => {
      const d = e.detail || {};
      term.write(
        `\r\n\x1b[36m====================================================\x1b[0m\r\n` +
        `\x1b[1;33m[+] FACTORY GENERATION PIPELINE DISPATCHED\x1b[0m\r\n` +
        `\x1b[37mTarget Role : \x1b[1;32m${d.role || "Target Role"}\x1b[0m\r\n` +
        `\x1b[37mTarget Org  : \x1b[1;36m${d.company || "Target Company"}\x1b[0m\r\n` +
        `\x1b[37mMatched Skills: \x1b[90m${(d.skills || []).slice(0, 6).join(", ")}\x1b[0m\r\n` +
        `\x1b[35mCover Letter: \x1b[0m${d.generateCoverLetter ? "\x1b[32mENABLED\x1b[0m" : "\x1b[33mDISABLED\x1b[0m"}\r\n` +
        `\x1b[90mMulti-agent synthesis in progress (ACR bullets, ATS gap audit, Typst compile)...\x1b[0m\r\n`
      );
    };

    const handleStateUpdated = (e: any) => {
      const s = e.detail || {};
      if (s.state === "AWAITING_JD_CLARIFICATION") {
        term.write(
          `\r\n\x1b[33m[AGENT-1] Missing/ambiguous JD details detected. Please answer the clarification modal.\x1b[0m\r\n`
        );
      } else if (s.state === "AWAITING_ATS_FEEDBACK") {
        const score = typeof s.ats_score === "number" ? `${s.ats_score.toFixed(1)}%` : "< 90%";
        const missing = (s.ats_review?.missing_must_have || []).join(", ") || "See modal";
        term.write(
          `\r\n\x1b[33m[AGENT-4] ATS Match: ${score} (< 90%). Missing: ${missing}\x1b[0m\r\n` +
          `\x1b[90mReview personalized questions in the Factory modal to rebuild (.docx) or pass as-is.\x1b[0m\r\n`
        );
      }
    };

    const handleGenCompleted = (e: any) => {
      const d = e.detail || {};
      const atsLine =
        typeof d.ats_score === "number"
          ? `\x1b[37mATS Score   : \x1b[1;32m${d.ats_score.toFixed(1)}%\x1b[0m\r\n`
          : "";
      const missingList = d.ats_review?.missing_must_have || [];
      const missingLine =
        missingList.length > 0
          ? `\x1b[37mMissing     : \x1b[33m${missingList.join(", ")}\x1b[0m\r\n`
          : "";
      term.write(
        `\r\n\x1b[32m====================================================\x1b[0m\r\n` +
        `\x1b[1;32m[+] RESUME SYNTHESIS & AUDIT COMPLETE!\x1b[0m\r\n` +
        `\x1b[37mCandidate   : \x1b[1;37m${d.candidate_name || "VARUN CHANDRA KOLA"} (${d.candidate_email || "kvarunchandra19@gmail.com"})\x1b[0m\r\n` +
        `\x1b[37mAudit Status: \x1b[1;32m${d.delivery_status || "VERIFIED"}\x1b[0m\r\n` +
        atsLine +
        missingLine +
        `\x1b[37mWord DOCX   : \x1b[1;36m${d.docx_path || "output/resume.docx"}\x1b[0m\r\n` +
        (d.pdf_path ? `\x1b[37mPDF Resume  : \x1b[1;36m${d.pdf_path}\x1b[0m\r\n` : "") +
        `\x1b[32m====================================================\x1b[0m\r\n\r\nAgent [CVENTS]> `
      );
    };

    const handleGenFailed = (e: any) => {
      const err = e.detail?.error || "Unknown error";
      term.write(
        `\r\n\x1b[31m[!] Factory generation error: ${err}\x1b[0m\r\n\r\nAgent [CVENTS]> `
      );
    };

    window.addEventListener("factory-generation-started", handleGenStarted);
    window.addEventListener("factory-state-updated", handleStateUpdated);
    window.addEventListener("factory-generation-completed", handleGenCompleted);
    window.addEventListener("factory-generation-failed", handleGenFailed);

    // Connect WebSocket
    connectSocket(term);

    // If there is a pending job prompt on initial open, trigger it
    if (pendingJobRef.current && pendingJobRef.current.id !== lastPromptedJobId.current) {
      setTimeout(() => {
        if (pendingJobRef.current && terminalRef.current) {
          printPromptBanner(pendingJobRef.current, terminalRef.current);
        }
      }, 300);
    }

    // Resize listener with ResizeObserver for crisp, flicker-free terminal sizing
    const handleResize = () => {
      try {
        fitAddon.fit();
        if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
          wsRef.current.send(
            JSON.stringify({
              type: "resize",
              cols: term.cols,
              rows: term.rows,
            })
          );
        }
      } catch {
        // ignore
      }
    };
    window.addEventListener("resize", handleResize);

    const resizeObserver = new ResizeObserver(() => {
      requestAnimationFrame(() => {
        try {
          if (
            fitAddonRef.current &&
            terminalRef.current &&
            containerRef.current &&
            containerRef.current.clientWidth > 0 &&
            containerRef.current.clientHeight > 0
          ) {
            fitAddonRef.current.fit();
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(
                JSON.stringify({
                  type: "resize",
                  cols: terminalRef.current.cols,
                  rows: terminalRef.current.rows,
                })
              );
            }
          }
        } catch {
          // ignore
        }
      });
    });

    if (containerRef.current) {
      resizeObserver.observe(containerRef.current);
    }

    return () => {
      window.removeEventListener("factory-generation-started", handleGenStarted);
      window.removeEventListener("factory-state-updated", handleStateUpdated);
      window.removeEventListener("factory-generation-completed", handleGenCompleted);
      window.removeEventListener("factory-generation-failed", handleGenFailed);
      if (container) {
        container.removeEventListener("paste", handleContainerPaste);
      }
      resizeObserver.disconnect();
      window.removeEventListener("resize", handleResize);
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      term.dispose();
      terminalRef.current = null;
      fitAddonRef.current = null;
    };
  }, [isOpen]);

  // Connect or Reconnect WebSocket
  const connectSocket = async (term: Terminal) => {
    setConnectionStatus("connecting");
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }

    try {
      term.reset();
      const token = await getSessionToken();
      const wsUrl = `${WS_BASE_URL}/ws/terminal?token=${token}`;
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnectionStatus("connected");
        try {
          if (fitAddonRef.current) {
            fitAddonRef.current.fit();
          }
          ws.send(
            JSON.stringify({
              type: "resize",
              cols: term.cols,
              rows: term.rows,
            })
          );
        } catch {
          // ignore
        }
      };

      ws.onmessage = (event) => {
        // While user is feeding JD or confirming decision, suppress background shell stdout
        if (isFeedingJdRef.current || awaitingDecisionRef.current) {
          return;
        }
        term.write(event.data);
      };

      ws.onerror = () => {
        setConnectionStatus("error");
        term.write(
          "\r\n\x1b[1;31m[WebSocket Connection Error]\x1b[0m\r\n" +
          `\x1b[90mCould not connect to local backend at ${WS_BASE_URL}/ws/terminal\x1b[0m\r\n` +
          "\x1b[33mEnsure the backend server is running in a terminal:\x1b[0m\r\n" +
          "  \x1b[1;32mpython -m backend.main\x1b[0m\r\n" +
          "\x1b[90mOnce running, click [RCN] in the titlebar to reconnect.\x1b[0m\r\n\r\n"
        );
      };

      ws.onclose = () => {
        setConnectionStatus("disconnected");
      };

      // Track typed text on the current line to catch quick 'feed' or 'jd' commands
      let normalLineTracker = "";

      // Stream user input from xterm to WebSocket
      term.onData((data) => {
        // Intercept single keystroke decision if factory pipeline prompt is pending
        if (awaitingDecisionRef.current) {
          const isYes = data === "y" || data === "Y";
          if (isYes || data === "n" || data === "N" || data === "\r" || data === "\n" || data === "\r\n") {
            awaitingDecisionRef.current = false;
            const choiceEcho = isYes
              ? "y\r\n\x1b[32m[+] COVER LETTER: ENABLED\x1b[0m"
              : "N\r\n\x1b[33m[-] COVER LETTER: DISABLED\x1b[0m";
            term.write(
              `${choiceEcho}\r\n\x1b[90mFactory generation engine dispatched...\x1b[0m\r\n`
            );

            const role =
              detectedRoleRef.current || pendingJobRef.current?.roleName || "Target Role";
            const rawText =
              pastedJdTextRef.current || pendingJobRef.current?.rawText || "";

            if (ws.readyState === WebSocket.OPEN) {
              try {
                ws.send(
                  JSON.stringify({
                    event: "cover_letter_decision",
                    generate_cover_letter: isYes,
                    role: role,
                  })
                );
              } catch {
                // ignore
              }
            }

            if (
              typeof window !== "undefined" &&
              (window as any).processRealJdText &&
              rawText
            ) {
              (window as any).processRealJdText(rawText, role, isYes);
            }

            onDecisionRef.current?.(isYes);

            term.write(
              `\x1b[36m[+] Feeder Bot dispatched: picked up JD sheet from desk\x1b[0m\r\n` +
              `\x1b[36m[+] Deposited into intake box -> Factory active & multi-agent synthesis running\x1b[0m\r\n`
            );

            return;
          }

          // Any other key while prompt is active: alert with bell
          term.write("\x07");
          return;
        }

        // Intercept Job Description text entry mode
        if (isFeedingJdRef.current) {
          // Interrupt / Cancel (Ctrl+C code \x03)
          if (data === "\x03") {
            cancelJdIntake();
            return;
          }

          // Enter key pressed (Enter / Return on keyboard: \r, \n, or \r\n)
          if (data === "\r" || data === "\n" || data === "\r\n") {
            term.write("\r\n");
            const trimmed = jdBufferRef.current.trim();
            if (isCancelInput(trimmed)) {
              cancelJdIntake();
              return;
            }

            if (
              trimmed.toLowerCase().endsWith(":submit") ||
              trimmed.toLowerCase().endsWith(":done") ||
              trimmed.length >= 25
            ) {
              const cleanText = trimmed.replace(/:(submit|done)$/i, "").trim();
              submitPastedJd(cleanText, term);
              return;
            }

            term.write(
              "\x1b[90m(Paste JD text or type :submit to finish, or type 'abort' to cancel)\x1b[0m\r\n\x1b[1;36mJD>>> \x1b[0m"
            );
            return;
          }

          // Backspace
          if (data === "\x7f" || data === "\b") {
            if (jdBufferRef.current.length > 0) {
              jdBufferRef.current = jdBufferRef.current.slice(0, -1);
              term.write("\b \b");
            }
            return;
          }

          // Pasted multi-character chunk (pasting in xterm: multiple characters)
          if (data.length > 1) {
            handleIncomingJdText(data);
            return;
          }

          // Typing regular single character
          jdBufferRef.current += data;
          term.write(data);
          return;
        }

        // --- Real-Time Native System Terminal Mode ---
        // Catch quick commands typed in the shell like 'feed' or 'jd'
        if (data === "\r" || data === "\n") {
          const typedCmd = normalLineTracker.trim().toLowerCase();
          normalLineTracker = "";
          if (
            typedCmd === "feed" ||
            typedCmd === "feed jd" ||
            typedCmd === "jd" ||
            typedCmd === "/feed" ||
            typedCmd === "/jd"
          ) {
            if (ws.readyState === WebSocket.OPEN) {
              ws.send("\r\n");
            }
            startJdFeedPrompt();
            return;
          }
        } else if (data === "\x7f" || data === "\b") {
          normalLineTracker = normalLineTracker.slice(0, -1);
        } else if (data === "\x03") {
          normalLineTracker = "";
        } else if (data.length === 1 && data >= " ") {
          normalLineTracker += data;
        }

        // Forward all raw keystrokes (characters, tabs, arrow keys, signals) directly to ConPTY
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(data);
        }
      });
    } catch {
      setConnectionStatus("error");
    }
  };

  // Respond to pending job prompts when terminal is already open
  useEffect(() => {
    if (
      isOpen &&
      pendingJob &&
      terminalRef.current &&
      pendingJob.id !== lastPromptedJobId.current
    ) {
      printPromptBanner(pendingJob, terminalRef.current);
    }
  }, [pendingJob, isOpen]);

  if (!isOpen) return null;

  const sizeClasses = isMaximized
    ? "w-[880px] max-w-[calc(100vw-80px)] h-[calc(100vh-120px)] top-[10%]"
    : "w-[640px] max-w-[calc(100vw-80px)] h-[480px] max-h-[calc(100vh-140px)] top-[16%]";

  return (
    <div
      className={`fixed left-[66px] ${sizeClasses} bg-slate-950/95 border-2 border-sky-500/70 shadow-[4px_4px_0px_0px_rgba(2,6,23,0.95)] backdrop-blur-md flex flex-col rounded-none z-50`}
    >
      {/* Terminal Titlebar & Controls */}
      <div className="h-9 px-3 bg-slate-900/95 border-b border-sky-500/40 flex items-center justify-between shrink-0 select-none">
        <div className="flex items-center gap-2">
          {/* Pixelated >_ Icon */}
          <svg
            className="w-4 h-4 text-cyan-400 filter drop-shadow-[1px_1px_0_rgba(0,0,0,1)]"
            viewBox="0 0 16 16"
            fill="currentColor"
            style={{ shapeRendering: "crispEdges" }}
          >
            <rect x="2" y="3" width="2" height="2" />
            <rect x="4" y="5" width="2" height="2" />
            <rect x="6" y="7" width="2" height="2" />
            <rect x="4" y="9" width="2" height="2" />
            <rect x="2" y="11" width="2" height="2" />
            <rect x="9" y="11" width="5" height="2" />
          </svg>
          <span className="font-pixel text-xs text-sky-200 tracking-wider">TERMINAL.</span>
          <div className="flex items-center gap-1.5 font-pixel ml-1">
            <span
              className={`w-2 h-2 rounded-none ${
                connectionStatus === "connected"
                  ? "bg-emerald-400 animate-pulse shadow-[0_0_6px_#34d399]"
                  : connectionStatus === "connecting"
                  ? "bg-amber-400 animate-spin"
                  : "bg-rose-500"
              }`}
            />
            <span className="font-pixel text-slate-400 uppercase text-[8px] tracking-wider">{connectionStatus}</span>
          </div>
        </div>

        {/* Window action buttons - 100% Voxel / Pixel Controls */}
        <div className="flex items-center gap-1.5 text-slate-400 font-pixel">
          <button
            onClick={() => terminalRef.current && connectSocket(terminalRef.current)}
            title="Reconnect Session"
            className="px-1.5 py-0.5 rounded-none font-pixel text-[9px] uppercase tracking-wide bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-sky-300 border border-slate-700 hover:border-sky-400 shadow-[1px_1px_0px_0px_rgba(2,6,23,0.9)] active:translate-x-0.5 active:translate-y-0.5 transition-all cursor-pointer"
          >
            RCN
          </button>
          <button
            onClick={() => setIsMaximized((prev) => !prev)}
            title={isMaximized ? "Restore Size" : "Maximize Window"}
            className="px-1.5 py-0.5 rounded-none font-pixel text-[9px] uppercase tracking-wide bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-sky-300 border border-slate-700 hover:border-sky-400 shadow-[1px_1px_0px_0px_rgba(2,6,23,0.9)] active:translate-x-0.5 active:translate-y-0.5 transition-all cursor-pointer"
          >
            {isMaximized ? "[_]" : "[^]"}
          </button>
          <button
            onClick={onClose}
            title="Close Terminal Window"
            className="px-1.5 py-0.5 rounded-none font-pixel text-[10px] uppercase font-bold bg-rose-950/60 hover:bg-rose-900 text-rose-300 hover:text-rose-100 border border-rose-800 hover:border-rose-400 shadow-[1px_1px_0px_0px_rgba(2,6,23,0.9)] active:translate-x-0.5 active:translate-y-0.5 transition-all ml-1 cursor-pointer"
          >
            X
          </button>
        </div>
      </div>

      {/* Sleek Subheader Action Bar */}
      <div className="px-3 py-1 bg-slate-900/80 border-b border-sky-500/20 flex items-center justify-between select-none shrink-0">
        <div className="flex items-center gap-2">
          {!isFeedingState ? (
            <>
              <button
                onClick={startJdFeedPrompt}
                className="px-2 py-0.5 rounded-none font-pixel text-[9px] tracking-wide bg-sky-950/90 hover:bg-sky-900 text-sky-200 border border-sky-400 font-bold shadow-[1px_1px_0px_0px_rgba(2,6,23,0.9)] active:translate-x-0.5 active:translate-y-0.5 transition-all cursor-pointer flex items-center gap-1 shrink-0"
                title="Open Target Job Description intake prompt"
              >
                <span className="text-sky-400 font-pixel">&gt;</span> FEED JD
              </button>
              <button
                onClick={async () => {
                  try {
                    const text = await navigator.clipboard.readText();
                    if (text) {
                      handleIncomingJdText(text);
                    }
                  } catch {
                    startJdFeedPrompt();
                  }
                }}
                className="px-2 py-0.5 rounded-none font-pixel text-[9px] tracking-wide bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-600 font-bold shadow-[1px_1px_0px_0px_rgba(2,6,23,0.9)] active:translate-x-0.5 active:translate-y-0.5 transition-all cursor-pointer flex items-center gap-1 shrink-0"
                title="Paste Job Description directly from system clipboard"
              >
                PASTE JD
              </button>
            </>
          ) : (
            <>
              <button
                onClick={async () => {
                  try {
                    const text = await navigator.clipboard.readText();
                    if (text) {
                      handleIncomingJdText(text);
                    }
                  } catch {}
                }}
                className="px-2 py-0.5 rounded-none font-pixel text-[9px] tracking-wide bg-emerald-950/90 hover:bg-emerald-900 text-emerald-200 border border-emerald-400 font-bold shadow-[1px_1px_0px_0px_rgba(2,6,23,0.9)] active:translate-x-0.5 active:translate-y-0.5 transition-all cursor-pointer flex items-center gap-1 shrink-0"
                title="Paste clipboard text into current intake"
              >
                PASTE CLIPBOARD
              </button>
              <button
                onClick={cancelJdIntake}
                className="px-2 py-0.5 rounded-none font-pixel text-[9px] tracking-wide bg-rose-950/90 hover:bg-rose-900 text-rose-200 border border-rose-500 font-bold shadow-[1px_1px_0px_0px_rgba(2,6,23,0.9)] active:translate-x-0.5 active:translate-y-0.5 transition-all cursor-pointer flex items-center gap-1 shrink-0"
                title="Cancel and abort intake"
              >
                X ABORT / CANCEL
              </button>
            </>
          )}
        </div>
        <span className="font-pixel text-[8px] text-slate-500 uppercase tracking-widest">
          {isFeedingState
            ? "Type 'abort' or ':cancel' to exit intake"
            : "Type 'feed' or paste JD directly"}
        </span>
      </div>

      {/* xterm Canvas Container */}
      <div
        ref={containerRef}
        className="flex-1 w-full bg-[#050811] p-2 overflow-hidden pixelated"
      />
    </div>
  );
};
