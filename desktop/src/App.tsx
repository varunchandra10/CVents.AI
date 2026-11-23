import React, { useEffect, useState } from "react";
import { fetchHealth, getSessionToken, StackHealthResponse } from "./api/client";

export default function App(): JSX.Element {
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

    // Establish WebSocket telemetry verification
    let ws: WebSocket | null = null;
    const connectWs = async () => {
      const token = await getSessionToken();
      const wsUrl = `ws://127.0.0.1:8000/ws/workflow/dashboard-init?token=${token}`;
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

  return (
    <div style={{ maxWidth: "800px", margin: "40px auto", padding: "24px", fontFamily: "sans-serif" }}>
      {/* Header */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "24px" }}>
        <div>
          <h1 style={{ margin: "0 0 8px 0", fontSize: "24px", color: "#38bdf8" }}>
            CVents.AI — Local Monolith Health
          </h1>
          <p style={{ margin: 0, color: "#94a3b8", fontSize: "14px" }}>
            Phase 1 Desktop Shell & Sidecar Watchdog Verification
          </p>
        </div>
        <button
          onClick={refreshHealth}
          disabled={loading}
          style={{
            background: "#2563eb",
            color: "white",
            border: "none",
            borderRadius: "6px",
            padding: "8px 16px",
            cursor: "pointer",
            fontWeight: "bold",
          }}
        >
          {loading ? "Checking..." : "Refresh"}
        </button>
      </div>

      {/* IPC & Token Bar */}
      <div
        style={{
          background: "#1e293b",
          padding: "12px 16px",
          borderRadius: "8px",
          marginBottom: "20px",
          fontSize: "13px",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <div>
          <span style={{ color: "#94a3b8" }}>Session Token: </span>
          <code style={{ color: "#a5b4fc" }}>
            {sessionToken ? `${sessionToken.slice(0, 16)}...` : "(open-local dev mode)"}
          </code>
        </div>
        <div>
          <span style={{ color: "#94a3b8" }}>WebSocket: </span>
          <span
            style={{
              color: wsStatus === "connected" ? "#4ade80" : "#f87171",
              fontWeight: "bold",
            }}
          >
            {wsStatus.toUpperCase()}
          </span>
          {lastPing && (
            <span style={{ color: "#64748b", marginLeft: "8px", fontSize: "11px" }}>
              (Ping: {new Date(lastPing).toLocaleTimeString()})
            </span>
          )}
        </div>
      </div>

      {/* Error state */}
      {error && (
        <div style={{ background: "#7f1d1d", color: "#fecaca", padding: "16px", borderRadius: "8px", marginBottom: "20px" }}>
          <strong>Connection Error:</strong> {error}
        </div>
      )}

      {/* Health Dashboard Card */}
      {health && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "16px" }}>
          {/* Database Card */}
          <div style={{ background: "#1e293b", padding: "20px", borderRadius: "8px", border: "1px solid #334155" }}>
            <h3 style={{ margin: "0 0 12px 0", color: "#60a5fa", display: "flex", justifyContent: "space-between" }}>
              SQLite Database
              <span style={{ color: health.database.is_healthy ? "#4ade80" : "#f87171", fontSize: "14px" }}>
                {health.database.status}
              </span>
            </h3>
            <ul style={{ margin: 0, paddingLeft: "20px", color: "#cbd5e1", fontSize: "14px", lineHeight: "1.8" }}>
              <li>Core Tables: <strong>{health.database.tables_present_count} / 12</strong></li>
              <li>Journal Mode: <strong>{health.database.journal_mode.toUpperCase()}</strong></li>
              <li>Foreign Keys: <strong>{health.database.foreign_keys_enabled ? "ENFORCED" : "OFF"}</strong></li>
            </ul>
          </div>

          {/* Ollama Runtime Card */}
          <div style={{ background: "#1e293b", padding: "20px", borderRadius: "8px", border: "1px solid #334155" }}>
            <h3 style={{ margin: "0 0 12px 0", color: "#f472b6", display: "flex", justifyContent: "space-between" }}>
              Ollama LLM Runtime
              <span style={{ color: health.ollama.is_healthy ? "#4ade80" : "#fbbf24", fontSize: "14px" }}>
                {health.ollama.status}
              </span>
            </h3>
            <ul style={{ margin: 0, paddingLeft: "20px", color: "#cbd5e1", fontSize: "14px", lineHeight: "1.8" }}>
              <li>Endpoint: <code>{health.ollama.base_url}</code></li>
              <li>Status: <strong>{health.ollama.is_healthy ? "READY" : "OFFLINE / MISSING WEIGHTS"}</strong></li>
              <li>Models: <strong>{health.ollama.models_available.length > 0 ? health.ollama.models_available.join(", ") : "None loaded"}</strong></li>
            </ul>
          </div>

          {/* Storage Disk Card */}
          <div style={{ background: "#1e293b", padding: "20px", borderRadius: "8px", border: "1px solid #334155" }}>
            <h3 style={{ margin: "0 0 12px 0", color: "#34d399", display: "flex", justifyContent: "space-between" }}>
              Storage Disk
              <span style={{ color: health.disk.is_healthy ? "#4ade80" : "#f87171", fontSize: "14px" }}>
                {health.disk.status}
              </span>
            </h3>
            <ul style={{ margin: 0, paddingLeft: "20px", color: "#cbd5e1", fontSize: "14px", lineHeight: "1.8" }}>
              <li>Free Space: <strong>{health.disk.free_gb} GB ({health.disk.free_percent}%)</strong></li>
              <li>Total Disk: <strong>{health.disk.total_gb} GB</strong></li>
              <li>Location: <code style={{ fontSize: "12px" }}>{health.disk.path}</code></li>
            </ul>
          </div>

          {/* Core Service Overall Card */}
          <div style={{ background: "#1e293b", padding: "20px", borderRadius: "8px", border: "1px solid #334155" }}>
            <h3 style={{ margin: "0 0 12px 0", color: "#a78bfa", display: "flex", justifyContent: "space-between" }}>
              Local Core Service
              <span style={{ color: health.status === "OK" ? "#4ade80" : "#fbbf24", fontSize: "14px" }}>
                {health.status}
              </span>
            </h3>
            <ul style={{ margin: 0, paddingLeft: "20px", color: "#cbd5e1", fontSize: "14px", lineHeight: "1.8" }}>
              <li>Binding: <strong>127.0.0.1:8000 (Loopback only)</strong></li>
              <li>Security: <strong>Zero External Egress (Air-Gapped)</strong></li>
              <li>Last Checked: <strong>{new Date(health.timestamp).toLocaleTimeString()}</strong></li>
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
