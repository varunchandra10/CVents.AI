import { FC } from "react";

interface ProjectFolderIconProps {
  isOpen: boolean;
  onClick: () => void;
  projectCount?: number;
  className?: string;
}

export const ProjectFolderIcon: FC<ProjectFolderIconProps> = ({
  isOpen,
  onClick,
  projectCount = 4,
  className = "",
}) => {
  return (
    <button
      onClick={onClick}
      title={`Project Markdown Folder [📁 projects: ${projectCount} .md]`}
      className={`relative font-pixel select-none cursor-pointer flex items-center justify-center w-9 h-9 rounded-none border-2 transition-all active:translate-x-0.5 active:translate-y-0.5 shadow-[2px_2px_0px_0px_rgba(2,6,23,0.95)] ${
        isOpen
          ? "bg-amber-500 text-slate-950 border-amber-300 font-bold"
          : "bg-slate-900/95 text-amber-400 border-amber-500/60 hover:bg-slate-800 hover:border-amber-400 hover:text-amber-300"
      } ${className}`}
    >
      {/* 100% Crisp Pixelated / Voxelated Folder Icon */}
      <svg
        className={`w-5 h-5 ${isOpen ? "text-slate-950" : "text-amber-400"} filter drop-shadow-[1px_1px_0_rgba(0,0,0,1)]`}
        viewBox="0 0 16 16"
        fill="currentColor"
        style={{ shapeRendering: "crispEdges" }}
      >
        {/* Pixel Folder Tab */}
        <rect x="2" y="3" width="5" height="2" />
        {/* Pixel Folder Back & Front Body */}
        <rect x="2" y="5" width="12" height="8" />
        {/* Folder Highlight Line */}
        <rect x="3" y="6" width="10" height="1" fill={isOpen ? "#020617" : "#fde68a"} />
      </svg>

      {/* Mini Pixel Count Badge */}
      <span
        className={`absolute -top-1.5 -right-1.5 px-1 font-pixel text-[8px] font-bold border ${
          isOpen
            ? "bg-slate-950 text-amber-300 border-amber-400"
            : "bg-amber-500 text-slate-950 border-amber-300"
        } shadow-[1px_1px_0px_rgba(0,0,0,1)]`}
      >
        {projectCount}
      </span>
    </button>
  );
};
