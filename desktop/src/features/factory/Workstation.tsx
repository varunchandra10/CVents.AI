import { FC } from "react";
import {
  VaultReaderSprite,
  JDAnalyzerSprite,
  MatcherSprite,
  ResumeForgeSprite,
  QualityInspectorSprite,
} from "./sprites/WorkstationSprites";
import { WorkstationData, WorkstationId } from "./types";
import {
  FolderGit2,
  Scan,
  GitCompare,
  Wrench,
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  Loader2,
} from "lucide-react";

interface WorkstationProps {
  data: WorkstationData;
  isActive: boolean;
  stationNumber: number;
}

export const Workstation: FC<WorkstationProps> = ({ data, isActive, stationNumber }) => {
  const renderSprite = (id: WorkstationId) => {
    switch (id) {
      case "vault_reader":
        return <VaultReaderSprite status={data.status} className="w-10 h-10" />;
      case "jd_analyzer":
        return <JDAnalyzerSprite status={data.status} className="w-10 h-10" />;
      case "matcher_curator":
        return <MatcherSprite status={data.status} className="w-10 h-10" />;
      case "resume_forge":
        return <ResumeForgeSprite status={data.status} className="w-10 h-10" />;
      case "quality_inspector":
        return <QualityInspectorSprite status={data.status} className="w-10 h-10" />;
    }
  };

  const renderIcon = (id: WorkstationId) => {
    switch (id) {
      case "vault_reader":
        return <FolderGit2 className="w-4 h-4 text-sky-400" />;
      case "jd_analyzer":
        return <Scan className="w-4 h-4 text-sky-400" />;
      case "matcher_curator":
        return <GitCompare className="w-4 h-4 text-sky-400" />;
      case "resume_forge":
        return <Wrench className="w-4 h-4 text-sky-400" />;
      case "quality_inspector":
        return <ShieldCheck className="w-4 h-4 text-sky-400" />;
    }
  };

  // Status styling
  const getStatusBadge = () => {
    switch (data.status) {
      case "running":
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-mono font-medium bg-sky-950/80 text-sky-300 border border-sky-800">
            <Loader2 className="w-2.5 h-2.5 animate-spin" />
            ACTIVE
          </span>
        );
      case "completed":
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-mono font-medium bg-emerald-950/80 text-emerald-300 border border-emerald-800">
            <CheckCircle2 className="w-2.5 h-2.5" />
            READY
          </span>
        );
      case "error":
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-mono font-medium bg-rose-950/80 text-rose-300 border border-rose-800">
            <AlertCircle className="w-2.5 h-2.5" />
            HALTED
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-mono font-medium bg-slate-800 text-slate-400">
            STANDBY
          </span>
        );
    }
  };

  const borderClass =
    isActive || data.status === "running"
      ? "border-sky-500/80 shadow-[0_0_12px_rgba(56,189,248,0.12)] bg-slate-900"
      : data.status === "completed"
      ? "border-emerald-600/60 bg-slate-900/90"
      : "border-slate-800 bg-slate-900/50";

  return (
    <div className={`flex flex-col rounded-lg border p-3.5 transition-all duration-300 ${borderClass}`}>
      {/* Header bar */}
      <div className="flex items-center justify-between mb-2.5">
        <div className="flex items-center gap-2">
          <span className="w-5 h-5 rounded flex items-center justify-center bg-slate-800 text-slate-300 text-[10px] font-mono font-bold">
            {stationNumber}
          </span>
          {renderIcon(data.id)}
          <span className="text-xs font-semibold text-slate-200 tracking-wide">{data.name}</span>
        </div>
        {getStatusBadge()}
      </div>

      {/* Main visual & status area */}
      <div className="flex items-center gap-3 py-2 px-1">
        <div className="p-2 rounded bg-slate-950/70 border border-slate-800/80 shrink-0">
          {renderSprite(data.id)}
        </div>
        <div className="flex flex-col min-w-0">
          <span className="text-[11px] font-mono text-slate-400 truncate">{data.subAgentTitle}</span>
          <p className="text-[11px] text-slate-400/90 line-clamp-2 mt-0.5 leading-snug">
            {data.description}
          </p>
          {data.metricLabel && (
            <div className="flex items-center gap-1.5 mt-1.5 font-mono text-[10px]">
              <span className="text-slate-500">{data.metricLabel}:</span>
              <span className="text-sky-300 font-semibold">{data.metricValue}</span>
            </div>
          )}
        </div>
      </div>

      {/* Progress bar */}
      <div className="w-full bg-slate-950 rounded-full h-1.5 mt-2.5 overflow-hidden">
        <div
          className={`h-full transition-all duration-500 ${
            data.status === "completed"
              ? "bg-emerald-500"
              : data.status === "running"
              ? "bg-sky-400"
              : "bg-slate-700"
          }`}
          style={{ width: `${data.progress}%` }}
        />
      </div>

      {/* Latest log line */}
      {data.logs.length > 0 && (
        <div className="mt-2 pt-2 border-t border-slate-800/80">
          <p className="text-[10px] font-mono text-slate-400 truncate">
            &gt; {data.logs[data.logs.length - 1]}
          </p>
        </div>
      )}
    </div>
  );
};
