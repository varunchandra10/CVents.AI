import { FC, useState } from "react";
import { HitlChoice } from "../engine/types";

interface HitlClarificationModalProps {
  isOpen: boolean;
  onSubmit: (choice: HitlChoice) => void;
  onClose: () => void;
}

export const HitlClarificationModal: FC<HitlClarificationModalProps> = ({ isOpen, onSubmit, onClose }) => {
  const [selectedChoice, setSelectedChoice] = useState<HitlChoice>("CONFIRM_ADD");

  if (!isOpen) return null;

  return (
    <div className="absolute top-16 left-1/2 -translate-x-1/2 z-40 w-[92%] max-w-xl bg-slate-900/95 border border-sky-500/40 shadow-2xl shadow-sky-950/70 rounded-2xl p-5 backdrop-blur-md transition-all duration-500 flex flex-col gap-3.5">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-lg bg-sky-500/20 border border-sky-400/50 flex items-center justify-center text-sky-400 text-xs font-mono font-bold">
            A6
          </div>
          <div>
            <div className="text-xs font-bold text-sky-300 font-mono tracking-wider flex items-center gap-2">
              AGENT 6: HITL INTERVIEWER
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
            </div>
            <div className="text-[11px] text-slate-400">Human-in-the-Loop Clarification Engine</div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-[10px] font-mono text-amber-300 bg-amber-950/60 border border-amber-500/40 px-2.5 py-1 rounded-full font-bold">
            ATS MATCH: 84% &lt; 90%
          </span>
        </div>
      </div>

      {/* Question Prompt */}
      <div className="text-xs text-slate-200 leading-relaxed">
        To reach the <strong className="text-emerald-400 font-mono">90%+ ATS threshold</strong>, the JD heavily prioritizes{" "}
        <strong className="text-sky-300 font-mono">Kubernetes (EKS)</strong> and{" "}
        <strong className="text-sky-300 font-mono">Apache Kafka</strong>. How should the agents reflect this in your resume?
      </div>

      {/* Options */}
      <div className="flex flex-col gap-2">
        <label
          onClick={() => setSelectedChoice("CONFIRM_ADD")}
          className={`flex items-start gap-3 p-3 rounded-xl border cursor-pointer transition-all ${
            selectedChoice === "CONFIRM_ADD"
              ? "bg-slate-800 border-sky-500/60 ring-1 ring-sky-400/30"
              : "bg-slate-800/40 hover:bg-slate-800/70 border-slate-700/60"
          }`}
        >
          <input
            type="radio"
            name="hitlOption"
            value="CONFIRM_ADD"
            checked={selectedChoice === "CONFIRM_ADD"}
            onChange={() => setSelectedChoice("CONFIRM_ADD")}
            className="mt-0.5 accent-sky-400 cursor-pointer"
          />
          <div className="flex-1 text-[11px]">
            <div className="font-bold text-sky-200 flex items-center gap-2">
              <span className="text-[9px] bg-sky-500/20 text-sky-300 px-1.5 py-0.5 rounded font-mono font-semibold">
                (Recommended)
              </span>
              [+] Yes, incorporate with project context
            </div>
            <div className="text-slate-400 mt-0.5">
              Highlight container deployment (Docker/K8s) and stream pub/sub from Project Titan.
            </div>
          </div>
        </label>

        <label
          onClick={() => setSelectedChoice("TRANSFERABLE")}
          className={`flex items-start gap-3 p-3 rounded-xl border cursor-pointer transition-all ${
            selectedChoice === "TRANSFERABLE"
              ? "bg-slate-800 border-sky-500/60 ring-1 ring-sky-400/30"
              : "bg-slate-800/40 hover:bg-slate-800/70 border-slate-700/60"
          }`}
        >
          <input
            type="radio"
            name="hitlOption"
            value="TRANSFERABLE"
            checked={selectedChoice === "TRANSFERABLE"}
            onChange={() => setSelectedChoice("TRANSFERABLE")}
            className="mt-0.5 accent-sky-400 cursor-pointer"
          />
          <div className="flex-1 text-[11px]">
            <div className="font-bold text-slate-200">[~] Frame adjacent skills transferably</div>
            <div className="text-slate-400 mt-0.5">
              Frame RabbitMQ &amp; microservices background as readily transferable to Kafka/K8s.
            </div>
          </div>
        </label>

        <label
          onClick={() => setSelectedChoice("SKIP_HONEST")}
          className={`flex items-start gap-3 p-3 rounded-xl border cursor-pointer transition-all ${
            selectedChoice === "SKIP_HONEST"
              ? "bg-slate-800 border-sky-500/60 ring-1 ring-sky-400/30"
              : "bg-slate-800/40 hover:bg-slate-800/70 border-slate-700/60"
          }`}
        >
          <input
            type="radio"
            name="hitlOption"
            value="SKIP_HONEST"
            checked={selectedChoice === "SKIP_HONEST"}
            onChange={() => setSelectedChoice("SKIP_HONEST")}
            className="mt-0.5 accent-sky-400 cursor-pointer"
          />
          <div className="flex-1 text-[11px]">
            <div className="font-bold text-slate-300">[-] Skip these skills (Keep honest gap audit)</div>
            <div className="text-slate-400 mt-0.5">
              Do not add to resume. Document the gap honestly in ATS_friendly.txt.
            </div>
          </div>
        </label>
      </div>

      {/* Action Buttons */}
      <div className="flex items-center justify-between pt-1">
        <button
          onClick={onClose}
          className="text-xs font-mono text-slate-400 hover:text-slate-200 transition-colors px-3 py-1.5 rounded-lg hover:bg-slate-800/60"
        >
          Cancel
        </button>
        <button
          onClick={() => onSubmit(selectedChoice)}
          className="bg-gradient-to-r from-sky-500 to-indigo-600 hover:from-sky-400 hover:to-indigo-500 text-white font-mono font-bold text-xs px-5 py-2 rounded-xl shadow-lg shadow-sky-600/30 hover:shadow-sky-500/50 transition-all flex items-center gap-1.5"
        >
          CONFIRM DECISION &gt;
        </button>
      </div>
    </div>
  );
};
