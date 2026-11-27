import { FC } from "react";
import { PowerTelemetry } from "../engine/types";

interface HardwarePowerModalProps {
  isOpen: boolean;
  power: PowerTelemetry;
  onClose: () => void;
}

export const HardwarePowerModal: FC<HardwarePowerModalProps> = ({ isOpen, power, onClose }) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/70 backdrop-blur-sm">
      <div className="w-full max-w-md bg-slate-900 border border-slate-700/80 rounded-2xl shadow-2xl p-5 flex flex-col gap-4 text-xs font-mono">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-amber-400 animate-pulse" />
            <h3 className="font-bold text-slate-100 text-sm">FACTORY POWER SUBSTATION & TELEMETRY</h3>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-slate-100 px-2 py-1 rounded bg-slate-800/60 hover:bg-slate-800"
          >
            ✕
          </button>
        </div>

        {/* Telemetry Metrics */}
        <div className="grid grid-cols-2 gap-2.5">
          <div className="p-3 bg-slate-950/70 border border-slate-800 rounded-xl">
            <span className="text-[10px] text-slate-400">POWER SOURCE</span>
            <div className="text-emerald-400 font-bold text-sm mt-0.5">
              {power.acConnected ? "AC MAIN GRID" : "BATTERY BACKUP"}
            </div>
            <div className="text-[10px] text-slate-500 mt-1">
              {power.charging ? "Charging Active" : "Discharging"}
            </div>
          </div>

          <div className="p-3 bg-slate-950/70 border border-slate-800 rounded-xl">
            <span className="text-[10px] text-slate-400">BATTERY LEVEL</span>
            <div className="text-amber-300 font-bold text-sm mt-0.5">{power.batteryLevel}%</div>
            <div className="text-[10px] text-slate-500 mt-1">Health: {power.batteryHealth}</div>
          </div>

          <div className="p-3 bg-slate-950/70 border border-slate-800 rounded-xl">
            <span className="text-[10px] text-slate-400">HARDWARE CPU WORKERS</span>
            <div className="text-sky-300 font-bold text-sm mt-0.5">{power.cpuCores} Threads</div>
            <div className="text-[10px] text-slate-500 mt-1">Parallel Pipeline Cores</div>
          </div>

          <div className="p-3 bg-slate-950/70 border border-slate-800 rounded-xl">
            <span className="text-[10px] text-slate-400">SYSTEM MEMORY POOL</span>
            <div className="text-indigo-300 font-bold text-sm mt-0.5">{power.memoryGb} GB RAM</div>
            <div className="text-[10px] text-slate-500 mt-1">Factory Buffer Cache</div>
          </div>
        </div>

        {/* Grid Information */}
        <div className="border border-slate-800 rounded-xl p-3 bg-slate-950/40 flex flex-col gap-1.5 text-[11px] text-slate-400">
          <div className="flex justify-between">
            <span>Grid Voltage:</span>
            <span className="text-emerald-400">230V / 50Hz Stable</span>
          </div>
          <div className="flex justify-between">
            <span>Transformer Phase:</span>
            <span className="text-slate-200">Balanced 3-Phase Industrial</span>
          </div>
          <div className="flex justify-between">
            <span>Emergency Failover:</span>
            <span className="text-emerald-400">ARMED (Seamless UPS Transition)</span>
          </div>
        </div>

        {/* Dismiss Button */}
        <div className="flex justify-end pt-1">
          <button
            onClick={onClose}
            className="px-5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 transition-all font-bold"
          >
            DISMISS
          </button>
        </div>
      </div>
    </div>
  );
};
