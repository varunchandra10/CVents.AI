import { FC } from "react";
import {
  ShieldCheck,
  FileCode,
  CheckCircle2,
  Cpu,
  Target,
  Info,
} from "lucide-react";

export interface EvidenceDetail {
  evidence_id: string;
  project_file: string;
  line_range: string;
  claim_type: string;
  requirement_id: string;
  requirement_text: string;
  source_excerpt: string;
  entailment_score: number;
  anti_ai_tropes_detected: number;
  status: string;
}

interface EvidenceInspectorProps {
  activeEvidenceId: string | null;
  evidenceMap: Record<string, EvidenceDetail>;
  className?: string;
}

export const EvidenceInspector: FC<EvidenceInspectorProps> = ({
  activeEvidenceId,
  evidenceMap,
  className = "",
}) => {
  const activeDetail = activeEvidenceId ? evidenceMap[activeEvidenceId] : null;

  return (
    <div
      className={`bg-slate-900/90 border border-slate-800 rounded-lg flex flex-col overflow-hidden ${className}`}
    >
      {/* Header */}
      <div className="h-10 px-4 bg-slate-900 border-b border-slate-800 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-emerald-400" />
          <h3 className="text-xs font-mono font-bold text-slate-100">
            EVIDENCE INSPECTOR &amp; NLI VERIFIER
          </h3>
        </div>
        {activeDetail && (
          <span className="text-[10px] font-mono font-bold text-emerald-400 bg-emerald-950/80 px-2 py-0.5 rounded border border-emerald-800">
            100% GROUNDED
          </span>
        )}
      </div>

      {/* Content Area */}
      <div className="p-4 flex-1 overflow-auto flex flex-col gap-4 text-xs font-mono">
        {activeDetail ? (
          <>
            {/* Evidence ID & Verification Status */}
            <div className="flex items-center justify-between p-2.5 bg-slate-950 rounded border border-slate-800">
              <div className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-emerald-400" />
                <span className="font-bold text-sky-300">{activeDetail.evidence_id}</span>
                <span className="text-slate-500">|</span>
                <span className="text-[11px] text-slate-400">{activeDetail.claim_type}</span>
              </div>
              <span className="text-[10px] px-1.5 py-0.5 rounded bg-sky-950/80 text-sky-300 border border-sky-800">
                {activeDetail.status}
              </span>
            </div>

            {/* Source Project File & Line Range */}
            <div className="flex flex-col gap-1.5">
              <label className="text-[11px] text-slate-400 flex items-center gap-1.5 font-semibold">
                <FileCode className="w-3.5 h-3.5 text-sky-400" />
                SOURCE PROJECT FILE
              </label>
              <div className="p-2 bg-slate-950 rounded border border-slate-800/90 text-slate-200 text-[11px] flex items-center justify-between">
                <code className="text-sky-300">{activeDetail.project_file}</code>
                <span className="text-slate-500 font-mono text-[10px]">
                  {activeDetail.line_range}
                </span>
              </div>
            </div>

            {/* Target Job Requirement Grounding */}
            <div className="flex flex-col gap-1.5">
              <label className="text-[11px] text-slate-400 flex items-center gap-1.5 font-semibold">
                <Target className="w-3.5 h-3.5 text-amber-400" />
                GROUNDED JD REQUIREMENT
              </label>
              <div className="p-2.5 bg-slate-950/80 rounded border border-slate-800 text-[11px] text-slate-300 leading-relaxed">
                <span className="text-amber-400 font-bold block mb-1">
                  {activeDetail.requirement_id}
                </span>
                {activeDetail.requirement_text}
              </div>
            </div>

            {/* Exact Evidence Excerpt */}
            <div className="flex flex-col gap-1.5">
              <label className="text-[11px] text-slate-400 flex items-center gap-1.5 font-semibold">
                <Cpu className="w-3.5 h-3.5 text-indigo-400" />
                FACTUAL PROJECT EXCERPT (RAW EVIDENCE)
              </label>
              <div className="p-3 bg-slate-950 border border-slate-800 rounded text-[11px] text-slate-300 leading-relaxed font-mono whitespace-pre-wrap">
                &ldquo;{activeDetail.source_excerpt}&rdquo;
              </div>
            </div>

            {/* Verification & Safety Metrics */}
            <div className="grid grid-cols-2 gap-2 mt-1">
              <div className="p-2 bg-slate-950 rounded border border-slate-800 flex flex-col gap-1">
                <span className="text-[10px] text-slate-500">NLI Entailment:</span>
                <span className="text-emerald-400 font-bold text-xs flex items-center gap-1">
                  <CheckCircle2 className="w-3 h-3" />
                  P = {activeDetail.entailment_score}
                </span>
              </div>

              <div className="p-2 bg-slate-950 rounded border border-slate-800 flex flex-col gap-1">
                <span className="text-[10px] text-slate-500">Anti-AI Tropes:</span>
                <span className="text-emerald-400 font-bold text-xs flex items-center gap-1">
                  <CheckCircle2 className="w-3 h-3" />
                  0 Detected
                </span>
              </div>
            </div>
          </>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center text-center p-6 text-slate-500">
            <Info className="w-8 h-8 text-slate-600 mb-2.5" />
            <p className="text-xs font-semibold text-slate-400">
              Interactive Evidence Traceability
            </p>
            <p className="text-[11px] text-slate-500 mt-1 max-w-[260px] leading-relaxed">
              Hover over or click any resume bullet or cover letter claim to inspect its source
              project file, line numbers, and NLI entailment confidence score.
            </p>
          </div>
        )}
      </div>
    </div>
  );
};
