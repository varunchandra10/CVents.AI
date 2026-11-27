import { FC, useEffect, useState, useCallback } from "react";
import {
  fetchHealth,
  getSessionToken,
  StackHealthResponse,
  WS_BASE_URL,
  API_HOST,
} from "./api/client";
import { AgentFactoryCanvas } from "./features/factory/AgentFactoryCanvas";
import { GenerationShowcase } from "./features/preview/GenerationShowcase";
import { TerminalDrawer } from "./features/terminal/TerminalDrawer";
import { TerminalIcon } from "./features/terminal/TerminalIcon";
import { FirstLaunchWizard } from "./features/wizard/FirstLaunchWizard";
import { RefreshCw, Server } from "lucide-react";

export default function App(): JSX.Element {
  const [activeTab, setActiveTab] = useState<"factory" | "review" | "health">("factory");
  const [isTerminalOpen, setIsTerminalOpen] = useState<boolean>(false);
  const [showWizard, setShowWizard] = useState<boolean>(false);
  const [health, setHealth] = useState<StackHealthResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [sessionToken, setToken] = useState<string>("");
  const [wsStatus, setWsStatus] = useState<string>("disconnected");
  const [lastPing, setLastPing] = useState<string>("");

  const refreshHealth = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchHealth();
      setHealth(data);
    } catch (err: unknown) {
      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("Failed to reach local FastAPI backend.");
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    getSessionToken().then((t) => {
      setToken(t);
    });
    refreshHealth();

    // Check if first-launch wizard should open
    if (!localStorage.getItem("cvents_wizard_completed")) {
      setShowWizard(true);
    }

    // Establish WebSocket telemetry verification
    let ws: WebSocket | null = null;
    const connectWs = async () => {
      const token = await getSessionToken();
      const wsUrl = `${WS_BASE_URL}/ws/workflow/dashboard-init?token=${token}`;
      try {
        ws = new WebSocket(wsUrl);
        ws.onopen = () => setWsStatus("connected");
        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            if (data.event === "ping") {
              setLastPing(data.timestamp);
            }
          } catch {
            // ignore
          }
        };
        ws.onerror = () => setWsStatus("error");
        ws.onclose = () => setWsStatus("closed");
      } catch {
        setWsStatus("failed");
      }
    };

    connectWs();
    return () => {
      if (ws) {
        ws.close();
      }
    };
  }, []);

  const handleViewArtifacts = useCallback(() => {
    setActiveTab("review");
  }, []);

  return (
    <div className="w-screen h-screen bg-[#050811] text-slate-100 flex flex-col font-sans overflow-hidden select-none">
      {/* Main Body - Full Screen Agent Factory */}
      <main className="w-full h-full flex-1 overflow-hidden relative">
        {activeTab === "factory" ? (
          <AgentFactoryCanvas onViewArtifacts={handleViewArtifacts} />
        ) : activeTab === "review" ? (
          <GenerationShowcase onBack={() => setActiveTab("factory")} />
        ) : (
          <div className="max-w-4xl mx-auto p-6 flex flex-col gap-5 overflow-auto h-full">
            <div className="flex items-center justify-between pb-3 border-b border-slate-800">
              <div className="flex items-center gap-3">
                <button
                  onClick={() => setActiveTab("factory")}
                  className="px-3 py-1.5 rounded bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-mono font-medium text-sky-400 hover:text-sky-300 transition-colors flex items-center gap-1.5 cursor-pointer shadow-sm"
                >
                  ← Back to Factory
                </button>
                <div>
                  <h2 className="text-lg font-bold font-mono text-sky-400">
                    Local Monolith Stack Health
                  </h2>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Phase 1 Desktop Shell &amp; Sidecar Watchdog Verification
                  </p>
                </div>
              </div>
              <button
                onClick={refreshHealth}
                disabled={loading}
                className="px-3 py-1.5 rounded bg-sky-600 hover:bg-sky-500 text-white text-xs font-mono font-semibold flex items-center gap-1.5 transition-colors disabled:opacity-50 cursor-pointer"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
                {loading ? "Checking..." : "Refresh"}
              </button>
            </div>

            {/* Session Token Card */}
            <div className="bg-slate-900 border border-slate-800 rounded p-3 text-xs font-mono flex items-center justify-between">
              <span className="text-slate-400">Session Token:</span>
              <code className="text-indigo-300">
                {sessionToken ? `${sessionToken.slice(0, 24)}...` : "(open-local dev mode)"}
              </code>
            </div>

            {error && (
              <div className="bg-rose-950/70 border border-rose-800 rounded p-4 text-xs font-mono text-rose-200">
                <strong>Connection Error:</strong> {error}
              </div>
            )}

            {health && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <HealthCard
                  title="SQLite Database"
                  status={health.database.status}
                  isHealthy={health.database.is_healthy}
                  items={[
                    { label: "Core Tables", value: `${health.database.tables_present_count} / 12` },
                    { label: "Journal Mode", value: health.database.journal_mode.toUpperCase() },
                    {
                      label: "Foreign Keys",
                      value: health.database.foreign_keys_enabled ? "ENFORCED" : "OFF",
                    },
                  ]}
                />
                <HealthCard
                  title="Ollama LLM Runtime"
                  status={health.ollama.status}
                  isHealthy={health.ollama.is_healthy}
                  items={[
                    { label: "Endpoint", value: health.ollama.base_url },
                    {
                      label: "Models Loaded",
                      value:
                        health.ollama.models_available.length > 0
                          ? health.ollama.models_available.join(", ")
                          : "None loaded",
                    },
                  ]}
                />
                <HealthCard
                  title="Storage Disk"
                  status={health.disk.status}
                  isHealthy={health.disk.is_healthy}
                  items={[
                    {
                      label: "Free Space",
                      value: `${health.disk.free_gb} GB (${health.disk.free_percent}%)`,
                    },
                    { label: "Total Capacity", value: `${health.disk.total_gb} GB` },
                    { label: "Storage Path", value: health.disk.path },
                  ]}
                />
                <HealthCard
                  title="Local Core Service"
                  status={health.status}
                  isHealthy={health.status === "OK"}
                  items={[
                    { label: "Binding", value: API_HOST },
                    { label: "Security", value: "Air-Gapped Loopback" },
                    { label: "WebSocket", value: wsStatus.toUpperCase() },
                    {
                      label: "Last Ping",
                      value: lastPing ? new Date(lastPing).toLocaleTimeString() : "Pending",
                    },
                  ]}
                />
              </div>
            )}
          </div>
        )}
      </main>

      {/* Floating Pixelated Terminal Drawer Toggle on Left (Aligned with Terminal Window Top) */}
      <div className="fixed left-4 top-[22%] z-40">
        <TerminalIcon
          isOpen={isTerminalOpen}
          onClick={() => setIsTerminalOpen(!isTerminalOpen)}
        />
      </div>

      {/* Embedded In-App Terminal Drawer */}
      <TerminalDrawer
        isOpen={isTerminalOpen}
        onClose={() => setIsTerminalOpen(false)}
      />

      {/* First-Launch System Setup Wizard */}
      <FirstLaunchWizard
        isOpen={showWizard}
        onClose={() => setShowWizard(false)}
        onComplete={() => setShowWizard(false)}
      />
    </div>
  );
}

interface HealthCardProps {
  title: string;
  status: string;
  isHealthy: boolean;
  items: Array<{ label: string; value: string }>;
}

const HealthCard: FC<HealthCardProps> = ({ title, status, isHealthy, items }) => (
  <div className="bg-slate-900 border border-slate-800 rounded-lg p-4 flex flex-col gap-3">
    <div className="flex items-center justify-between pb-2 border-b border-slate-800">
      <div className="flex items-center gap-2">
        <Server className="w-4 h-4 text-sky-400" />
        <h3 className="text-xs font-mono font-bold text-slate-200">{title}</h3>
      </div>
      <span
        className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
          isHealthy
            ? "bg-emerald-950/80 text-emerald-300 border-emerald-800"
            : "bg-amber-950/80 text-amber-300 border-amber-800"
        }`}
      >
        {status}
      </span>
    </div>
    <ul className="flex flex-col gap-1.5 text-xs font-mono">
      {items.map((it, idx) => (
        <li key={idx} className="flex items-center justify-between text-slate-400">
          <span>{it.label}:</span>
          <span className="text-slate-200 font-medium truncate max-w-[200px]">{it.value}</span>
        </li>
      ))}
    </ul>
  </div>
);
