import { FC } from "react";
import { WorkstationStatus } from "../types";

interface SpriteProps {
  status: WorkstationStatus;
  className?: string;
}

/** 1. Vault Reader: Retro filing cabinet with blinking read-head LEDs */
export const VaultReaderSprite: FC<SpriteProps> = ({ status, className = "w-10 h-10" }) => {
  const isRunning = status === "running";
  const ledColor = isRunning ? "#38bdf8" : status === "completed" ? "#34d399" : "#64748b";

  return (
    <svg viewBox="0 0 24 24" className={`pixelated ${className}`} fill="none" shapeRendering="crispEdges">
      {/* Cabinet Frame */}
      <rect x="4" y="2" width="16" height="20" fill="#1e293b" />
      <rect x="5" y="3" width="14" height="18" fill="#334155" />

      {/* Drawer 1 */}
      <rect x="6" y="5" width="12" height="4" fill="#1e293b" />
      <rect x="10" y="7" width="4" height="1" fill="#94a3b8" />
      <rect x="7" y="6" width="2" height="1" fill={ledColor} />

      {/* Drawer 2 */}
      <rect x="6" y="10" width="12" height="4" fill="#1e293b" />
      <rect x="10" y="12" width="4" height="1" fill="#94a3b8" />
      <rect x="7" y="11" width="2" height="1" fill={isRunning ? "#f59e0b" : ledColor} />

      {/* Drawer 3 */}
      <rect x="6" y="15" width="12" height="4" fill="#1e293b" />
      <rect x="10" y="17" width="4" height="1" fill="#94a3b8" />
      <rect x="7" y="16" width="2" height="1" fill={ledColor} />
    </svg>
  );
};

/** 2. JD Analyzer: Radar & waveform analysis screen */
export const JDAnalyzerSprite: FC<SpriteProps> = ({ status, className = "w-10 h-10" }) => {
  const isRunning = status === "running";
  const waveColor = isRunning ? "#38bdf8" : status === "completed" ? "#34d399" : "#64748b";

  return (
    <svg viewBox="0 0 24 24" className={`pixelated ${className}`} fill="none" shapeRendering="crispEdges">
      {/* Monitor chassis */}
      <rect x="3" y="3" width="18" height="14" fill="#1e293b" />
      <rect x="4" y="4" width="16" height="12" fill="#0f172a" />
      {/* Base */}
      <rect x="10" y="17" width="4" height="3" fill="#334155" />
      <rect x="7" y="20" width="10" height="2" fill="#1e293b" />

      {/* Radar sweep / waveform */}
      <rect x="6" y="10" width="2" height="3" fill={waveColor} />
      <rect x="9" y="8" width="2" height="5" fill={waveColor} />
      <rect x="12" y="6" width="2" height="7" fill={waveColor} />
      <rect x="15" y="9" width="2" height="4" fill={waveColor} />

      {/* Blinking scanning dot */}
      {isRunning && <rect x="17" y="5" width="2" height="2" fill="#f43f5e" />}
    </svg>
  );
};

/** 3. Matcher & Curator: Interlocking mechanical gears */
export const MatcherSprite: FC<SpriteProps> = ({ status, className = "w-10 h-10" }) => {
  const isRunning = status === "running";
  const gearColor = isRunning ? "#38bdf8" : status === "completed" ? "#34d399" : "#475569";

  return (
    <svg viewBox="0 0 24 24" className={`pixelated ${className}`} fill="none" shapeRendering="crispEdges">
      {/* Background Frame */}
      <rect x="3" y="3" width="18" height="18" fill="#0f172a" />

      {/* Primary Gear */}
      <rect x="8" y="5" width="4" height="1" fill={gearColor} />
      <rect x="8" y="14" width="4" height="1" fill={gearColor} />
      <rect x="5" y="8" width="1" height="4" fill={gearColor} />
      <rect x="14" y="8" width="1" height="4" fill={gearColor} />

      <rect x="6" y="6" width="8" height="8" fill={gearColor} />
      <rect x="8" y="8" width="4" height="4" fill="#0f172a" />

      {/* Secondary Interlocking Gear */}
      <rect x="14" y="13" width="6" height="6" fill="#334155" />
      <rect x="16" y="15" width="2" height="2" fill="#0f172a" />
      <rect x="16" y="12" width="2" height="1" fill="#64748b" />
      <rect x="16" y="19" width="2" height="1" fill="#64748b" />
    </svg>
  );
};

/** 4. Resume Forge: Stamping press / Anvil with piston motion */
export const ResumeForgeSprite: FC<SpriteProps> = ({ status, className = "w-10 h-10" }) => {
  const isRunning = status === "running";
  const sparkColor = isRunning ? "#f59e0b" : "#64748b";

  return (
    <svg viewBox="0 0 24 24" className={`pixelated ${className}`} fill="none" shapeRendering="crispEdges">
      {/* Press Rig Header */}
      <rect x="4" y="2" width="16" height="3" fill="#1e293b" />
      <rect x="10" y="5" width="4" height="6" fill="#475569" />

      {/* Stamping Piston Head */}
      <rect x="7" y="11" width="10" height="3" fill="#334155" />

      {/* Anvil Base */}
      <rect x="5" y="18" width="14" height="4" fill="#1e293b" />
      <rect x="7" y="16" width="10" height="2" fill="#475569" />

      {/* Spark particles when running */}
      {isRunning ? (
        <>
          <rect x="4" y="14" width="2" height="2" fill={sparkColor} />
          <rect x="18" y="13" width="2" height="2" fill={sparkColor} />
          <rect x="9" y="15" width="6" height="1" fill="#fde047" />
        </>
      ) : status === "completed" ? (
        <rect x="9" y="15" width="6" height="1" fill="#34d399" />
      ) : null}
    </svg>
  );
};

/** 5. Quality & ATS Inspector: Security scan portal with status lamps */
export const QualityInspectorSprite: FC<SpriteProps> = ({ status, className = "w-10 h-10" }) => {
  const isRunning = status === "running";
  const passColor = status === "completed" ? "#34d399" : "#059669";
  const scanColor = isRunning ? "#38bdf8" : "#334155";

  return (
    <svg viewBox="0 0 24 24" className={`pixelated ${className}`} fill="none" shapeRendering="crispEdges">
      {/* Portal Arch */}
      <rect x="4" y="2" width="4" height="19" fill="#1e293b" />
      <rect x="16" y="2" width="4" height="19" fill="#1e293b" />
      <rect x="4" y="2" width="16" height="4" fill="#334155" />

      {/* Top Scanner Indicator Lamps */}
      <rect x="9" y="3" width="2" height="2" fill={passColor} />
      <rect x="13" y="3" width="2" height="2" fill={status === "error" ? "#f43f5e" : "#475569"} />

      {/* Laser Detection Beam */}
      <rect x="8" y="9" width="8" height="1" fill={scanColor} />
      <rect x="8" y="13" width="8" height="1" fill={scanColor} />
      <rect x="8" y="17" width="8" height="1" fill={scanColor} />

      {/* Base Feet */}
      <rect x="3" y="21" width="6" height="2" fill="#0f172a" />
      <rect x="15" y="21" width="6" height="2" fill="#0f172a" />
    </svg>
  );
};
