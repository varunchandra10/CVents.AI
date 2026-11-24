import { FC, useEffect, useRef, useState } from "react";
import { Terminal } from "@xterm/xterm";
import { FitAddon } from "@xterm/addon-fit";
import "@xterm/xterm/css/xterm.css";
import { getSessionToken } from "../../api/client";
import {
  X,
  Maximize2,
  Minimize2,
  Trash2,
  RefreshCw,
  Terminal as TerminalIconLucide,
  Play,
} from "lucide-react";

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

    // Create xterm instance
    const term = new Terminal({
      cursorBlink: true,
      cursorStyle: "block",
      fontFamily: "'JetBrains Mono', 'Fira Code', 'Courier New', monospace",
      fontSize: 12,
      lineHeight: 1.25,
      theme: {
        background: "#090d16", // slate-950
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
      const wsUrl = `ws://127.0.0.1:8000/ws/terminal?token=${token}`;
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

      // Stream user input from xterm to WebSocket
      term.onData((data) => {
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
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(cmd + "\r");
    }
  };

  // Clear Terminal
  const clearTerminal = () => {
    if (terminalRef.current) {
      terminalRef.current.clear();
    }
  };

  // Re-fit on maximize toggle
  useEffect(() => {
    const timer = setTimeout(() => {
      fitAddonRef.current?.fit();
    }, 150);
    return () => clearTimeout(timer);
  }, [isMaximized]);

  if (!isOpen) return null;

  const heightClass = isMaximized ? "h-[540px]" : "h-72";

  return (
    <div
      className={`w-full ${heightClass} border-t border-slate-800 bg-slate-950 flex flex-col shadow-2xl transition-all duration-200 z-50`}
    >
      {/* Terminal Titlebar & Controls */}
      <div className="h-9 px-4 bg-slate-900 border-b border-slate-800 flex items-center justify-between shrink-0 select-none">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1.5 text-xs font-mono font-bold text-slate-200">
            <TerminalIconLucide className="w-3.5 h-3.5 text-sky-400" />
            <span>LOCAL TERMINAL DRAWER</span>
          </div>

          <div className="flex items-center gap-1.5 text-[10px] font-mono">
            <span
              className={`w-1.5 h-1.5 rounded-full ${
                connectionStatus === "connected"
                  ? "bg-emerald-400 animate-pulse"
                  : connectionStatus === "connecting"
                  ? "bg-amber-400 animate-spin"
                  : "bg-rose-500"
              }`}
            />
            <span className="text-slate-400 uppercase">{connectionStatus}</span>
          </div>

          {/* Preset Quick Command Buttons */}
          <div className="hidden md:flex items-center gap-1.5 ml-4">
            <button
              onClick={() => sendCommand("python -m pytest tests -q")}
              className="px-2 py-0.5 rounded text-[10px] font-mono bg-slate-800 hover:bg-slate-700 text-slate-300 flex items-center gap-1 border border-slate-700"
              title="Run pytest unit tests"
            >
              <Play className="w-2.5 h-2.5 text-sky-400" />
              pytest
            </button>
            <button
              onClick={() => sendCommand("ollama list")}
              className="px-2 py-0.5 rounded text-[10px] font-mono bg-slate-800 hover:bg-slate-700 text-slate-300 flex items-center gap-1 border border-slate-700"
              title="Query Ollama models"
            >
              <Play className="w-2.5 h-2.5 text-amber-400" />
              ollama list
            </button>
            <button
              onClick={() => sendCommand("python -V ; node -v")}
              className="px-2 py-0.5 rounded text-[10px] font-mono bg-slate-800 hover:bg-slate-700 text-slate-300 flex items-center gap-1 border border-slate-700"
              title="Check runtime versions"
            >
              <Play className="w-2.5 h-2.5 text-emerald-400" />
              versions
            </button>
          </div>
        </div>

        {/* Window action buttons */}
        <div className="flex items-center gap-1 text-slate-400">
          <button
            onClick={clearTerminal}
            title="Clear Terminal Screen"
            className="p-1 rounded hover:bg-slate-800 hover:text-slate-200 transition-colors"
          >
            <Trash2 className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => terminalRef.current && connectSocket(terminalRef.current)}
            title="Reconnect Session"
            className="p-1 rounded hover:bg-slate-800 hover:text-slate-200 transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => setIsMaximized((prev) => !prev)}
            title={isMaximized ? "Restore Size" : "Maximize Drawer"}
            className="p-1 rounded hover:bg-slate-800 hover:text-slate-200 transition-colors"
          >
            {isMaximized ? (
              <Minimize2 className="w-3.5 h-3.5" />
            ) : (
              <Maximize2 className="w-3.5 h-3.5" />
            )}
          </button>
          <button
            onClick={onClose}
            title="Close Terminal Drawer"
            className="p-1 rounded hover:bg-rose-950 hover:text-rose-300 transition-colors ml-1"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* xterm Canvas Container */}
      <div
        ref={containerRef}
        className="flex-1 w-full bg-[#090d16] p-2 overflow-hidden"
      />
    </div>
  );
};
