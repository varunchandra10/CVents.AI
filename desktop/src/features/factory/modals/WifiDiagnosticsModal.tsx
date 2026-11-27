import { FC } from "react";
import { SystemNetwork } from "../engine/types";

interface WifiDiagnosticsModalProps {
  isOpen: boolean;
  network: SystemNetwork;
  onTestPing: () => void;
  onClose: () => void;
}

export const WifiDiagnosticsModal: FC<WifiDiagnosticsModalProps> = ({
  isOpen,
  network,
  onTestPing,
  onClose,
}) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/70 backdrop-blur-sm">
      <div className="w-full max-w-md bg-slate-900 border border-slate-700/80 rounded-2xl shadow-2xl p-5 flex flex-col gap-4 text-xs font-mono">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-cyan-400 animate-pulse" />
            <h3 className="font-bold text-slate-100 text-sm">SYSTEM WI-FI ACCESS POINT (AP-01)</h3>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-slate-100 px-2 py-1 rounded bg-slate-800/60 hover:bg-slate-800"
          >
            ✕
          </button>
        </div>

        {/* Status Breakdown */}
        <div className="grid grid-cols-2 gap-2.5">
          <div className="p-3 bg-slate-950/70 border border-slate-800 rounded-xl">
            <span className="text-[10px] text-slate-400">HARDWARE STATUS</span>
            <div className="text-emerald-400 font-bold text-sm mt-0.5">
              {network.online ? "ONLINE" : "DISCONNECTED"}
            </div>
            <div className="text-[10px] text-slate-500 mt-1">Uplink: Live 802.11ax</div>
          </div>

          <div className="p-3 bg-slate-950/70 border border-slate-800 rounded-xl">
            <span className="text-[10px] text-slate-400">LATENCY (PING)</span>
            <div className="text-cyan-300 font-bold text-sm mt-0.5">{network.ping} ms</div>
            <div className="text-[10px] text-slate-500 mt-1">Round-trip to loopback</div>
          </div>

          <div className="p-3 bg-slate-950/70 border border-slate-800 rounded-xl">
            <span className="text-[10px] text-slate-400">EST. BANDWIDTH</span>
            <div className="text-indigo-300 font-bold text-sm mt-0.5">{network.downlink} Mbps</div>
            <div className="text-[10px] text-slate-500 mt-1">Downlink Capacity</div>
          </div>

          <div className="p-3 bg-slate-950/70 border border-slate-800 rounded-xl">
            <span className="text-[10px] text-slate-400">ROUTER IP</span>
            <div className="text-slate-200 font-bold text-sm mt-0.5">192.168.1.1</div>
            <div className="text-[10px] text-slate-500 mt-1">WPA3 Industrial Mesh</div>
          </div>
        </div>

        {/* Factory Clients */}
        <div className="border border-slate-800 rounded-xl p-3 bg-slate-950/40">
          <div className="text-[11px] font-bold text-slate-300 mb-2">CONNECTED AGENT CONSOLES</div>
          <div className="flex flex-col gap-1.5 text-[11px] text-slate-400">
            <div className="flex justify-between">
              <span>Station 1 (Parser Bot):</span>
              <span className="text-cyan-400">192.168.1.101 &bull; -38 dBm (Strong)</span>
            </div>
            <div className="flex justify-between">
              <span>Station 2 (Retriever Bot):</span>
              <span className="text-purple-400">192.168.1.102 &bull; -42 dBm (Strong)</span>
            </div>
            <div className="flex justify-between">
              <span>Station 3 (Architect Bot):</span>
              <span className="text-emerald-400">192.168.1.103 &bull; -44 dBm (Strong)</span>
            </div>
            <div className="flex justify-between">
              <span>Station 4 (Auditor Bot):</span>
              <span className="text-amber-400">192.168.1.104 &bull; -48 dBm (Good)</span>
            </div>
          </div>
        </div>

        {/* Buttons */}
        <div className="flex items-center justify-between pt-1">
          <button
            onClick={onTestPing}
            disabled={network.pingTesting}
            className="px-4 py-2 rounded-xl bg-cyan-600/30 hover:bg-cyan-600/50 border border-cyan-500/40 text-cyan-200 font-bold transition-all"
          >
            {network.pingTesting ? "TESTING..." : "TEST LIVE PING"}
          </button>
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 transition-all"
          >
            DISMISS
          </button>
        </div>
      </div>
    </div>
  );
};
