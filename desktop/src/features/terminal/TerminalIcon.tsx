import { FC } from "react";

interface TerminalIconProps {
  isOpen: boolean;
  onClick: () => void;
  className?: string;
}

export const TerminalIcon: FC<TerminalIconProps> = ({ isOpen, onClick, className = "" }) => {
  return (
    <button
      onClick={onClick}
      title={isOpen ? "Close In-App Terminal" : "Open In-App Terminal [>_]"}
      className={`font-pixel select-none cursor-pointer flex items-center justify-center w-9 h-9 rounded-none border-2 transition-all active:translate-x-0.5 active:translate-y-0.5 shadow-[2px_2px_0px_0px_rgba(2,6,23,0.95)] ${
        isOpen
          ? "bg-sky-500 text-slate-950 border-sky-300 font-bold"
          : "bg-slate-900/95 text-cyan-400 border-sky-500/60 hover:bg-slate-800 hover:border-sky-400 hover:text-cyan-300"
      } ${className}`}
    >
      {/* 100% Crisp Pixelated / Voxelated Command Shell Prompt Icon (>_) */}
      <svg
        className={`w-5 h-5 ${isOpen ? "text-slate-950" : "text-cyan-400"} filter drop-shadow-[1px_1px_0_rgba(0,0,0,1)]`}
        viewBox="0 0 16 16"
        fill="currentColor"
        style={{ shapeRendering: "crispEdges" }}
      >
        <rect x="2" y="3" width="2" height="2" />
        <rect x="4" y="5" width="2" height="2" />
        <rect x="6" y="7" width="2" height="2" />
        <rect x="4" y="9" width="2" height="2" />
        <rect x="2" y="11" width="2" height="2" />
        <rect x="9" y="11" width="5" height="2" />
      </svg>
    </button>
  );
};
