import { FC } from "react";
import { Terminal } from "lucide-react";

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
      className={`flex items-center gap-1.5 px-2.5 py-1 rounded text-xs font-mono font-medium transition-all ${
        isOpen
          ? "bg-sky-500 text-slate-950 shadow-sm font-bold"
          : "bg-slate-900 text-slate-300 border border-slate-700 hover:border-sky-500 hover:text-sky-300"
      } ${className}`}
    >
      <Terminal className="w-3.5 h-3.5" />
      <span>[&gt;_]</span>
    </button>
  );
};
