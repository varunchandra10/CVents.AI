import { FC, useEffect, useState } from "react";
import { PixelMascotSprite } from "./sprites/PixelMascotSprite";
import { MascotState } from "./types";

interface PixelMascotProps {
  state: MascotState;
  currentStationIndex: number; // 0 to 4
  totalStations: number;
  statusMessage?: string;
}

export const PixelMascot: FC<PixelMascotProps> = ({
  state,
  currentStationIndex,
  totalStations,
  statusMessage = "Ready for instructions",
}) => {
  const [frame, setFrame] = useState<number>(0);

  // Walk-cycle frame ticking when walking or working
  useEffect(() => {
    if (state === "idle") {
      setFrame(0);
      return;
    }

    const interval = setInterval(() => {
      setFrame((prev) => (prev + 1) % 4);
    }, 200);

    return () => clearInterval(interval);
  }, [state]);

  // Calculate target horizontal percentage across the factory conveyor
  // Station index -1 = dropzone (far left, 5%), stations 0..4 = 20% to 90%
  const getHorizontalPosition = (): number => {
    if (state === "idle" || state === "collecting") {
      return 6;
    }
    const step = 80 / Math.max(1, totalStations - 1);
    return Math.min(92, 12 + currentStationIndex * step);
  };

  const hasClipboard = state !== "idle";
  const isCelebrating = state === "celebrating";

  return (
    <div className="relative w-full h-20 mb-4 bg-slate-950/80 border border-slate-800 rounded-lg overflow-hidden flex items-end px-4">
      {/* Conveyor Belt Track */}
      <div className="absolute bottom-0 left-0 right-0 h-4 bg-slate-900 border-t-2 border-slate-700 flex items-center justify-around opacity-60">
        {Array.from({ length: 24 }).map((_, i) => (
          <div key={i} className="w-1.5 h-1.5 bg-slate-700 rounded-none" />
        ))}
      </div>

      {/* Moving Mascot Container */}
      <div
        className="absolute bottom-3 transition-all duration-700 ease-in-out flex flex-col items-center"
        style={{ left: `${getHorizontalPosition()}%`, transform: "translateX(-50%)" }}
      >
        {/* Retro Pixel Speech / Status Bubble */}
        <div className="mb-1 px-2.5 py-1 bg-slate-900 text-sky-300 text-xs rounded border border-sky-800/80 shadow-md whitespace-nowrap flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-sky-400 animate-pulse" />
          <span className="font-mono text-[11px]">{statusMessage}</span>
        </div>

        {/* Mascot Pixel Art */}
        <PixelMascotSprite
          frame={frame}
          hasClipboard={hasClipboard}
          isCelebrating={isCelebrating}
          className="w-12 h-12 drop-shadow-md"
        />
      </div>
    </div>
  );
};
