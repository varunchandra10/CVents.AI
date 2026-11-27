import { FC, useState, useEffect } from "react";

export interface ProjectFileItem {
  fileName: string;
  title: string;
  category: string;
  tech: string[];
  evidenceCount: number;
}

interface ProjectFolderModalProps {
  isOpen: boolean;
  onClose: () => void;
  folderPath?: string;
  outputPath?: string;
  projectCount?: number;
  projects?: ProjectFileItem[];
  onSyncFolder?: (path: string) => Promise<{ projectCount: number; evidenceCount: number }>;
  onOutputPathChange?: (path: string) => void;
}

const DEFAULT_PROJECTS: ProjectFileItem[] = [
  {
    fileName: "01_distributed_kv_store.md",
    title: "Distributed Key-Value Storage Engine",
    category: "systems",
    tech: ["Go", "Raft", "RocksDB", "gRPC"],
    evidenceCount: 15,
  },
  {
    fileName: "02_realtime_analytics_pipeline.md",
    title: "Real-Time Stream Analytics Gateway",
    category: "data_engineering",
    tech: ["Kafka", "ClickHouse", "Flink", "Redis"],
    evidenceCount: 14,
  },
  {
    fileName: "03_high_throughput_api_gateway.md",
    title: "High-Throughput Edge API Gateway",
    category: "systems",
    tech: ["FastAPI", "AsyncIO", "Redis", "Docker"],
    evidenceCount: 13,
  },
  {
    fileName: "about_me.md",
    title: "Alex Mercer (Candidate Profile & Contact)",
    category: "profile",
    tech: ["Education", "Skills", "Contact"],
    evidenceCount: 11,
  },
];

export const ProjectFolderModal: FC<ProjectFolderModalProps> = ({
  isOpen,
  onClose,
  folderPath = "./projects/",
  outputPath = "./output/",
  projectCount,
  projects,
  onSyncFolder,
  onOutputPathChange,
}) => {
  const [currentPath, setCurrentPath] = useState<string>(folderPath);
  const [currentOutputPath, setCurrentOutputPath] = useState<string>(outputPath);
  const [isSyncing, setIsSyncing] = useState<boolean>(false);
  const [syncFeedback, setSyncFeedback] = useState<string | null>(null);

  useEffect(() => {
    if (folderPath) {
      setCurrentPath(folderPath);
    }
  }, [folderPath]);

  useEffect(() => {
    if (outputPath) {
      setCurrentOutputPath(outputPath);
    }
  }, [outputPath]);

  if (!isOpen) return null;

  const displayProjects = projects && projects.length > 0 ? projects : DEFAULT_PROJECTS;
  const countBadge = projectCount !== undefined ? projectCount : displayProjects.length;

  const handleSync = async () => {
    setIsSyncing(true);
    setSyncFeedback(null);
    try {
      if (onSyncFolder) {
        const res = await onSyncFolder(currentPath);
        setSyncFeedback(`Synced ${res.projectCount} files (${res.evidenceCount} claims)`);
      } else {
        setSyncFeedback("Synced successfully");
      }
      setTimeout(() => setSyncFeedback(null), 3500);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Sync failed. Check path.";
      setSyncFeedback(msg);
    } finally {
      setIsSyncing(false);
    }
  };

  return (
    <div
      className="fixed left-[66px] top-[22%] w-[440px] max-w-[calc(100vw-82px)] bg-slate-950/95 border-2 border-amber-500/70 shadow-[4px_4px_0px_0px_rgba(2,6,23,0.95)] backdrop-blur-md rounded-none z-50 flex flex-col font-pixel transition-all duration-200 select-none animate-in fade-in"
    >
      {/* Header */}
      <div className="h-9 px-3 bg-slate-900/95 border-b border-amber-500/40 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-2">
          {/* Pixel Folder SVG */}
          <svg
            className="w-4 h-4 text-amber-400 filter drop-shadow-[1px_1px_0_rgba(0,0,0,1)]"
            viewBox="0 0 16 16"
            fill="currentColor"
            style={{ shapeRendering: "crispEdges" }}
          >
            <rect x="2" y="3" width="5" height="2" />
            <rect x="2" y="5" width="12" height="8" />
            <rect x="3" y="6" width="10" height="1" fill="#fde68a" />
          </svg>
          <span className="font-pixel text-xs text-amber-300 tracking-wider">PROJECTS VAULT</span>
          <span className="px-1.5 py-0.2 rounded-none font-pixel text-[8px] uppercase tracking-wide bg-amber-500/20 text-amber-300 border border-amber-500/50">
            {countBadge} .MD
          </span>
        </div>

        {/* Header Controls */}
        <div className="flex items-center gap-1.5">
          <button
            onClick={handleSync}
            disabled={isSyncing}
            title={isSyncing ? "Scanning & Syncing..." : "Scan & Sync Markdown Vault"}
            className="w-6 h-6 rounded-none font-pixel bg-slate-900 hover:bg-slate-800 text-amber-300 hover:text-amber-200 border border-amber-500/50 hover:border-amber-400 shadow-[1px_1px_0px_rgba(2,6,23,0.9)] active:translate-x-0.5 active:translate-y-0.5 transition-all cursor-pointer flex items-center justify-center disabled:opacity-50"
          >
            <svg
              className={`w-3.5 h-3.5 ${isSyncing ? "animate-spin text-amber-400" : ""}`}
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.5"
              strokeLinecap="square"
              strokeLinejoin="miter"
              style={{ shapeRendering: "crispEdges" }}
            >
              <path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67" />
            </svg>
          </button>
          <button
            onClick={onClose}
            title="Close Vault Modal"
            className="w-6 h-6 rounded-none font-pixel text-[10px] uppercase font-bold bg-rose-950/60 hover:bg-rose-900 text-rose-300 hover:text-rose-100 border border-rose-800 hover:border-rose-400 shadow-[1px_1px_0px_rgba(2,6,23,0.9)] active:translate-x-0.5 active:translate-y-0.5 transition-all cursor-pointer flex items-center justify-center"
          >
            ✕
          </button>
        </div>
      </div>

      {/* Directory Paths Configuration: Projects & Output */}
      <div className="p-3 bg-slate-900/60 border-b border-slate-800/80 flex flex-col gap-2.5">
        {/* Projects Input */}
        <div className="flex flex-col gap-1">
          <div className="flex items-center justify-between text-[9px] text-slate-400 tracking-wide uppercase">
            <span>PROJECTS DIRECTORY:</span>
            {syncFeedback && (
              <span className="text-emerald-400 font-bold truncate max-w-[200px]" title={syncFeedback}>
                {syncFeedback}
              </span>
            )}
          </div>
          <div className="flex items-center gap-1.5">
            <input
              type="text"
              value={currentPath}
              onChange={(e) => setCurrentPath(e.target.value)}
              placeholder="./projects/"
              className="flex-1 px-2 py-1 bg-[#050811] border border-amber-500/40 text-amber-200 text-[10px] font-mono rounded-none outline-none focus:border-amber-400 placeholder:text-slate-600"
            />
            <button
              onClick={handleSync}
              disabled={isSyncing}
              className="px-2 py-1 bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-[9px] uppercase rounded-none border border-amber-300 shadow-[1px_1px_0px_rgba(2,6,23,0.9)] active:translate-x-0.5 active:translate-y-0.5 transition-all cursor-pointer disabled:opacity-50 shrink-0"
            >
              {isSyncing ? "SCANNING..." : "RELOAD"}
            </button>
          </div>
        </div>

        {/* Output Directory Field */}
        <div className="flex flex-col gap-1 pt-1.5 border-t border-slate-800/70">
          <div className="flex items-center justify-between text-[9px] text-slate-400 tracking-wide uppercase">
            <span>OUTPUT DIRECTORY:</span>
            <span className="text-slate-500 text-[8px]">GENERATED ARTIFACTS</span>
          </div>
          <div className="flex items-center gap-1.5">
            <input
              type="text"
              value={currentOutputPath}
              onChange={(e) => {
                setCurrentOutputPath(e.target.value);
                onOutputPathChange?.(e.target.value);
              }}
              placeholder="./output/"
              className="flex-1 px-2 py-1 bg-[#050811] border border-sky-500/40 text-sky-200 text-[10px] font-mono rounded-none outline-none focus:border-sky-400 placeholder:text-slate-600"
            />
            <span className="px-2 py-1 bg-slate-850 text-sky-300 text-[8px] font-bold uppercase font-mono border border-sky-500/30 select-none shrink-0">
              EXPORT
            </span>
          </div>
        </div>
      </div>

      {/* Scanned Project Files List with Pixel Scrollbar */}
      <div className="p-3 max-h-48 overflow-y-auto flex flex-col gap-2 [scrollbar-width:thin] [scrollbar-color:#334155_#050811] [&::-webkit-scrollbar]:w-2 [&::-webkit-scrollbar-track]:bg-[#050811] [&::-webkit-scrollbar-thumb]:bg-slate-700 hover:[&::-webkit-scrollbar-thumb]:bg-amber-500/80 [&::-webkit-scrollbar-button]:hidden">
        <div className="text-[9px] text-slate-400 uppercase tracking-wider select-none">
          DETECTED MARKDOWN EVIDENCE ({displayProjects.length} FILES):
        </div>

        {displayProjects.map((p) => (
          <div
            key={p.fileName}
            className="p-2 bg-[#090d16] border border-slate-800/80 hover:border-amber-500/40 transition-colors flex flex-col gap-1 rounded-none"
          >
            <div className="flex items-center justify-between gap-1">
              <span className="text-[10px] font-bold text-slate-200 truncate" title={p.title}>
                {p.title}
              </span>
              <span className="text-[8px] text-emerald-400 font-mono shrink-0">
                +{p.evidenceCount} claims
              </span>
            </div>
            <div className="flex items-center justify-between text-[8px] text-slate-400 font-mono">
              <span className="text-amber-400/80 truncate max-w-[240px]" title={p.fileName}>
                {p.fileName}
              </span>
              <span className="uppercase text-slate-500 shrink-0">{p.category}</span>
            </div>
            {p.tech && p.tech.length > 0 && (
              <div className="flex flex-wrap gap-1 mt-0.5">
                {p.tech.slice(0, 6).map((t) => (
                  <span
                    key={t}
                    className="px-1 py-0.2 bg-slate-800/80 text-sky-300 text-[8px] font-mono border border-slate-700/60"
                  >
                    {t}
                  </span>
                ))}
                {p.tech.length > 6 && (
                  <span className="px-1 py-0.2 text-slate-500 text-[8px] font-mono">
                    +{p.tech.length - 6} more
                  </span>
                )}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Pro Tip Footer */}
      <div className="p-2.5 bg-slate-900/90 border-t border-slate-800/80 text-[8px] text-slate-400 leading-normal flex items-start gap-1.5">
        <span className="text-amber-400 font-bold select-none">&bull;</span>
        <span>
          Only <strong className="text-slate-200">Target JD</strong> + this <strong className="text-slate-200">Projects Folder</strong> are required. Drop any new <code className="text-amber-300 font-mono">.md</code> project files here to instantly enrich your resume evidence.
        </span>
      </div>
    </div>
  );
};
