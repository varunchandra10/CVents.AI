import { FC, useEffect, useRef, useState } from "react";
import { Terminal } from "@xterm/xterm";
import { FitAddon } from "@xterm/addon-fit";
import "@xterm/xterm/css/xterm.css";
import { getSessionToken, WS_BASE_URL } from "../../api/client";

interface TerminalDrawerProps {
  isOpen: boolean;
  onClose: () => void;
}

export const TerminalDrawer: FC<TerminalDrawerProps> = ({ isOpen, onClose }) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const terminalRef = useRef<Terminal | null>(null);
  const fitAddonRef = useRef<FitAddon | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  const [isMaximized, setIsMaximized] = useState<boolean>(false);
  const [connectionStatus, setConnectionStatus] = useState<
    "connecting" | "connected" | "disconnected" | "error"
  >("disconnected");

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

    // Connect WebSocket
    connectSocket(term);

    // Resize listener
    const handleResize = () => {
      try {
        fitAddon.fit();
      } catch {
        // ignore
      }
    };
    window.addEventListener("resize", handleResize);

    return () => {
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
      const token = await getSessionToken();
      const wsUrl = `${WS_BASE_URL}/ws/terminal?token=${token}`;
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnectionStatus("connected");
      };

      ws.onmessage = (event) => {
        term.write(event.data);
      };

      ws.onerror = () => {
        setConnectionStatus("error");
        term.write("\r\n\x1b[31m[WebSocket Connection Error]\x1b[0m\r\n");
      };

      ws.onclose = () => {
        setConnectionStatus("disconnected");
      };

      // Local line buffer and command history for responsive terminal on Windows & POSIX
      let lineBuffer = "";
      const history: string[] = [];
      let historyIdx = -1;

      // Stream user input from xterm to WebSocket with local character echo & line buffering
      term.onData((data) => {
        // 1. Enter / Return: submit line
        if (data === "\r" || data === "\n") {
          term.write("\r\n");
          const cmdToSend = lineBuffer;
          if (cmdToSend.trim().length > 0) {
            history.push(cmdToSend);
            historyIdx = history.length;
          }
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(cmdToSend + "\r\n");
          }
          lineBuffer = "";
          return;
        }

        // 2. Backspace
        if (data === "\x7f" || data === "\b") {
          if (lineBuffer.length > 0) {
            lineBuffer = lineBuffer.slice(0, -1);
            term.write("\b \b");
          }
          return;
        }

        // 3. Ctrl+C (Interrupt)
        if (data === "\x03") {
          term.write("^C\r\n");
          lineBuffer = "";
          if (ws.readyState === WebSocket.OPEN) {
            ws.send("\x03\r\n");
          }
          return;
        }

        // 4. Ctrl+L (Clear Screen)
        if (data === "\x0c") {
          term.clear();
          term.write(lineBuffer);
          return;
        }

        // 5. Arrow Up (History Prev)
        if (data === "\x1b[A") {
          if (history.length > 0) {
            if (historyIdx > 0) {
              historyIdx--;
            } else {
              historyIdx = 0;
            }
            const prevCmd = history[historyIdx];
            term.write("\r\x1b[K" + prevCmd);
            lineBuffer = prevCmd;
          }
          return;
        }

        // 6. Arrow Down (History Next)
        if (data === "\x1b[B") {
          if (historyIdx < history.length - 1) {
            historyIdx++;
            const nextCmd = history[historyIdx];
            term.write("\r\x1b[K" + nextCmd);
            lineBuffer = nextCmd;
          } else {
            historyIdx = history.length;
            term.write("\r\x1b[K");
            lineBuffer = "";
          }
          return;
        }

        // 7. Printable characters (including space and tab)
        if (data >= " " || data === "\t") {
          lineBuffer += data;
          term.write(data);
          return;
        }

        // 8. Other control characters: forward to socket
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(data);
        }
      });
    } catch {
      setConnectionStatus("error");
    }
  };

  // Quick Command helper
  const sendCommand = (cmd: string) => {
    if (terminalRef.current) {
      terminalRef.current.write(cmd + "\r\n");
    }
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(cmd + "\r\n");
    }
  };

  // Clear Terminal
  const clearTerminal = () => {
    if (terminalRef.current) {
      terminalRef.current.clear();
    }
  };

  // Re-fit on maximize or open toggle
  useEffect(() => {
    const timer = setTimeout(() => {
      fitAddonRef.current?.fit();
    }, 150);
    return () => clearTimeout(timer);
  }, [isMaximized, isOpen]);

  if (!isOpen) return null;

  const sizeClasses = isMaximized
    ? "w-[720px] max-w-[calc(100vw-72px)] h-[calc(100vh-22%-60px)]"
    : "w-[390px] max-w-[calc(100vw-72px)] h-[calc(100vh-22%-140px)] max-h-[520px] min-h-[350px]";

  return (
    <div
      className={`fixed left-[58px] top-[22%] ${sizeClasses} bg-slate-950/95 border-2 border-sky-500/70 shadow-[4px_4px_0px_0px_rgba(2,6,23,0.95)] backdrop-blur-md flex flex-col rounded-none z-50 transition-all duration-200`}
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
            onClick={clearTerminal}
            title="Clear Terminal Screen"
            className="px-1.5 py-0.5 rounded-none font-pixel text-[9px] uppercase tracking-wide bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-sky-300 border border-slate-700 hover:border-sky-400 shadow-[1px_1px_0px_0px_rgba(2,6,23,0.9)] active:translate-x-0.5 active:translate-y-0.5 transition-all cursor-pointer"
          >
            CLR
          </button>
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

      {/* Preset Quick Command Chips - 100% Voxel / Pixel Buttons */}
      <div className="px-3 py-1.5 bg-slate-900/80 border-b border-sky-500/20 flex items-center gap-2 overflow-x-auto select-none shrink-0">
        <span className="font-pixel text-slate-400 text-[9px] uppercase tracking-wider">quick:</span>
        <button
          onClick={() => sendCommand("python -m pytest tests -q")}
          className="px-2 py-0.5 rounded-none font-pixel text-[9px] tracking-wide bg-slate-850 hover:bg-slate-800 text-sky-300 border border-sky-500/40 shadow-[1px_1px_0px_0px_rgba(2,6,23,0.9)] active:translate-x-0.5 active:translate-y-0.5 transition-all cursor-pointer flex items-center gap-1"
          title="Run pytest unit tests"
        >
          <span className="text-sky-400 font-pixel">&gt;</span> pytest
        </button>
        <button
          onClick={() => sendCommand("ollama list")}
          className="px-2 py-0.5 rounded-none font-pixel text-[9px] tracking-wide bg-slate-850 hover:bg-slate-800 text-amber-300 border border-amber-500/40 shadow-[1px_1px_0px_0px_rgba(2,6,23,0.9)] active:translate-x-0.5 active:translate-y-0.5 transition-all cursor-pointer flex items-center gap-1"
          title="Query Ollama models"
        >
          <span className="text-amber-400 font-pixel">&gt;</span> ollama
        </button>
        <button
          onClick={() => sendCommand("python -V ; node -v")}
          className="px-2 py-0.5 rounded-none font-pixel text-[9px] tracking-wide bg-slate-850 hover:bg-slate-800 text-emerald-300 border border-emerald-500/40 shadow-[1px_1px_0px_0px_rgba(2,6,23,0.9)] active:translate-x-0.5 active:translate-y-0.5 transition-all cursor-pointer flex items-center gap-1"
          title="Check runtime versions"
        >
          <span className="text-emerald-400 font-pixel">&gt;</span> versions
        </button>
      </div>

      {/* xterm Canvas Container */}
      <div
        ref={containerRef}
        className="flex-1 w-full bg-[#050811] p-2 overflow-hidden pixelated"
      />
    </div>
  );
};
