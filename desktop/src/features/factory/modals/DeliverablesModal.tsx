import { FC } from "react";

interface DeliverablesModalProps {
  isOpen: boolean;
  onDownloadDocx: () => void;
  onDownloadTxt: () => void;
  onClose: () => void;
}

export const DeliverablesModal: FC<DeliverablesModalProps> = ({
  isOpen,
  onDownloadDocx,
  onDownloadTxt,
  onClose,
}) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/70 backdrop-blur-sm">
      <div className="w-full max-w-md bg-slate-900 border border-slate-700/80 rounded-2xl shadow-2xl p-5 flex flex-col gap-4 text-xs font-mono">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-emerald-400 animate-pulse" />
            <h3 className="font-bold text-slate-100 text-sm">WOODEN SHELF DELIVERABLES</h3>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-slate-100 px-2 py-1 rounded bg-slate-800/60 hover:bg-slate-800"
          >
            ✕
          </button>
        </div>

        <div className="text-slate-300 text-[11px] leading-relaxed">
          The factory agents have finished tailoring and auditing your resume! Both in-memory artifacts are compiled and ready on the local disk shelf:
        </div>

        {/* Download cards */}
        <div className="flex flex-col gap-2.5">
          <button
            onClick={onDownloadDocx}
            className="p-3.5 rounded-xl bg-blue-950/40 hover:bg-blue-900/50 border border-blue-500/40 flex items-center justify-between text-left transition-all"
          >
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-lg bg-blue-600/30 border border-blue-400 flex items-center justify-center font-bold text-blue-300">
                W
              </div>
              <div>
                <div className="font-bold text-slate-100 text-xs">Tailored Resume (.docx)</div>
                <div className="text-[10px] text-slate-400">Microsoft Word clean format with STAR metrics</div>
              </div>
            </div>
            <span className="text-[11px] text-blue-400 font-bold">&darr; DOWNLOAD</span>
          </button>

          <button
            onClick={onDownloadTxt}
            className="p-3.5 rounded-xl bg-amber-950/40 hover:bg-amber-900/50 border border-amber-500/40 flex items-center justify-between text-left transition-all"
          >
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-lg bg-amber-600/30 border border-amber-400 flex items-center justify-center font-bold text-amber-300">
                TXT
              </div>
              <div>
                <div className="font-bold text-slate-100 text-xs">ATS Compliance & Gap Report (.txt)</div>
                <div className="text-[10px] text-slate-400">Full audit trail, keyword density &amp; decision log</div>
              </div>
            </div>
            <span className="text-[11px] text-amber-400 font-bold">&darr; DOWNLOAD</span>
          </button>
        </div>

        {/* Close Button */}
        <div className="flex justify-end pt-1">
          <button
            onClick={onClose}
            className="px-5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 transition-all font-bold"
          >
            CLOSE
          </button>
        </div>
      </div>
    </div>
  );
};
