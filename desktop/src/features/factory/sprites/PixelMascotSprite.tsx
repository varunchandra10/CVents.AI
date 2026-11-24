import { FC } from "react";

interface PixelMascotSpriteProps {
  frame?: number; // 0, 1, 2 (walk cycle)
  hasClipboard?: boolean;
  isCelebrating?: boolean;
  className?: string;
}

export const PixelMascotSprite: FC<PixelMascotSpriteProps> = ({
  frame = 0,
  hasClipboard = false,
  isCelebrating = false,
  className = "w-12 h-12",
}) => {
  // 24x24 retro pixel art grid rendered via SVG rectangles
  const legOffset1 = frame % 2 === 1 ? 1 : 0;
  const legOffset2 = frame % 2 === 0 ? 1 : 0;
  const armRaise = isCelebrating ? -2 : 0;

  return (
    <svg
      viewBox="0 0 24 24"
      className={`pixelated ${className}`}
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      shapeRendering="crispEdges"
    >
      {/* Antenna */}
      <rect x="11" y="1" width="2" height="3" fill="#64748b" />
      <rect x="10" y="0" width="4" height="2" fill="#38bdf8" />

      {/* Head Outer (Steel Slate) */}
      <rect x="6" y="4" width="12" height="7" fill="#334155" />
      <rect x="7" y="3" width="10" height="1" fill="#475569" />

      {/* Visor / Eye Sensor (Cyan Glow) */}
      <rect x="8" y="6" width="8" height="3" fill="#0f172a" />
      <rect x="9" y="7" width="2" height="1" fill="#38bdf8" />
      <rect x="13" y="7" width="2" height="1" fill="#38bdf8" />

      {/* Ear Mounts */}
      <rect x="5" y="6" width="1" height="3" fill="#64748b" />
      <rect x="18" y="6" width="1" height="3" fill="#64748b" />

      {/* Neck */}
      <rect x="10" y="11" width="4" height="1" fill="#1e293b" />

      {/* Torso / Chassis */}
      <rect x="7" y="12" width="10" height="6" fill="#1e293b" />
      <rect x="8" y="13" width="8" height="4" fill="#334155" />

      {/* Status LED on Chest */}
      <rect x="11" y="14" width="2" height="2" fill={isCelebrating ? "#34d399" : "#f59e0b"} />

      {/* Left Arm */}
      <rect x="5" y={13 + armRaise} width="2" height="4" fill="#475569" />

      {/* Right Arm / Clipboard Holder */}
      {hasClipboard ? (
        <>
          {/* Clipboard board */}
          <rect x="16" y="12" width="6" height="7" fill="#78350f" />
          <rect x="17" y="13" width="4" height="5" fill="#f8fafc" />
          {/* Clip */}
          <rect x="18" y="11" width="2" height="2" fill="#94a3b8" />
          {/* Arm holding clipboard */}
          <rect x="15" y="14" width="2" height="2" fill="#475569" />
        </>
      ) : (
        <rect x="17" y={13 + armRaise} width="2" height="4" fill="#475569" />
      )}

      {/* Legs with walking cycle offsets */}
      <rect x="8" y={18 + legOffset1} width="3" height={4 - legOffset1} fill="#475569" />
      <rect x="7" y={21} width="4" height="2" fill="#1e293b" />

      <rect x="13" y={18 + legOffset2} width="3" height={4 - legOffset2} fill="#475569" />
      <rect x="13" y={21} width="4" height="2" fill="#1e293b" />
    </svg>
  );
};
