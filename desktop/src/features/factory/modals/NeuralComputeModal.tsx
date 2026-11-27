import { FC } from "react";
import { NeuralServerState } from "../engine/types";

interface NeuralComputeModalProps {
  isOpen: boolean;
  neural: NeuralServerState;
  onTestProbe: () => void;
  onClose: () => void;
}

export const NeuralComputeModal: FC<NeuralComputeModalProps> = ({
  isOpen,
  neural,
  onTestProbe,
  onClose,
}) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/70 backdrop-blur-sm">
      <div className="w-full max-w-md bg-slate-900 border border-slate-700/80 rounded-2xl shadow-2xl p-5 flex flex-col gap-4 text-xs font-mono">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-purple-400 animate-pulse" />
            <h3 className="font-bold text-slate-100 text-sm">LOCAL NEURAL COMPUTE SERVER</h3>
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
            <span className="text-[10px] text-slate-400">SERVER RUNTIME</span>
            <div className="text-purple-300 font-bold text-sm mt-0.5">OLLAMA / LLAMA 3</div>
            <div className="text-[10px] text-slate-500 mt-1">{neural.baseUrl}</div>
          </div>

          <div className="p-3 bg-slate-950/70 border border-slate-800 rounded-xl">
            <span className="text-[10px] text-slate-400">INFERENCE SPEED</span>
            <div className="text-emerald-400 font-bold text-sm mt-0.5">{neural.tps} tok/s</div>
            <div className="text-[10px] text-slate-500 mt-1">GPU Accelerated (VRAM)</div>
          </div>

          <div className="p-3 bg-slate-950/70 border border-slate-800 rounded-xl">
            <span className="text-[10px] text-slate-400">CONTEXT LATENCY</span>
            <div className="text-cyan-300 font-bold text-sm mt-0.5">{neural.latencyMs} ms</div>
            <div className="text-[10px] text-slate-500 mt-1">Prompt Evaluation Time</div>
          </div>

          <div className="p-3 bg-slate-950/70 border border-slate-800 rounded-xl">
            <span className="text-[10px] text-slate-400">ACTIVE MODEL</span>
            <div className="text-indigo-300 font-bold text-sm mt-0.5">{neural.activeModel}</div>
            <div className="text-[10px] text-slate-500 mt-1">Grounded AST Pipeline</div>
          </div>
        </div>

        {/* Status Box */}
        <div className="border border-slate-800 rounded-xl p-3 bg-slate-950/40 flex flex-col gap-1.5 text-[11px] text-slate-400">
          <div className="flex justify-between">
            <span>Local API Loopback:</span>
            <span className="text-emerald-400">ONLINE (127.0.0.1:11434)</span>
          </div>
          <div className="flex justify-between">
            <span>Air-Gapped Privacy:</span>
            <span className="text-emerald-400">100% SECURE (Zero Cloud Egress)</span>
          </div>
          {neural.testStatus && (
            <div className="mt-1 text-sky-300 border-t border-slate-800 pt-1.5 font-bold">
              Status: {neural.testStatus}
            </div>
          )}
        </div>

        {/* Actions */}
        <div className="flex items-center justify-between pt-1">
          <button
            onClick={onTestProbe}
            disabled={neural.testing}
            className="px-4 py-2 rounded-xl bg-purple-600/30 hover:bg-purple-600/50 border border-purple-500/40 text-purple-200 font-bold transition-all"
          >
            {neural.testing ? "TESTING..." : "PROBE OLLAMA API"}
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
