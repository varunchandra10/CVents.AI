import { FC } from "react";
import { ClimateMode, LiveWeatherData, ViewMode } from "../engine/types";

interface FactoryHeaderProps {
  weather: LiveWeatherData;
  climateMode: ClimateMode;
  viewMode: ViewMode;
  isPlaying: boolean;
  isClockPaused: boolean;
  isDelivering: boolean;
  onOpenAreaModal: () => void;
  onSetClimate: (mode: ClimateMode) => void;
  onToggleClockPause: () => void;
  onFeedDocument: () => void;
  onToggleView: () => void;
  onTogglePlay: () => void;
}

export const FactoryHeader: FC<FactoryHeaderProps> = ({
  weather,
  climateMode,
  viewMode,
  isPlaying,
  isClockPaused,
  isDelivering,
  onOpenAreaModal,
  onSetClimate,
  onToggleClockPause,
  onFeedDocument,
  onToggleView,
  onTogglePlay,
}) => {
  return (
    <header className="absolute top-2 left-2 right-2 z-30 flex flex-wrap items-center justify-between gap-2 pointer-events-auto">
      {/* Left: Weather & Atmosphere Controls */}
      <div className="flex items-center gap-1.5 bg-slate-900/80 backdrop-blur-md border border-slate-800/80 px-2.5 py-1.5 rounded-xl shadow-lg">
        {/* Weather Chip Button */}
        <button
          onClick={onOpenAreaModal}
          className="flex items-center gap-1.5 px-2 py-0.5 rounded-lg bg-slate-800/60 hover:bg-slate-700/80 border border-slate-700/50 text-[11px] font-mono text-amber-300 font-bold transition-all"
        >
          <span className="w-2 h-2 rounded-full bg-amber-400 animate-pulse" />
          <span>
            {weather.areaName.toUpperCase()} {weather.temperatureC}°C {weather.isDay ? "DAY" : "NIGHT"} &bull;{" "}
            {weather.timeString}
          </span>
        </button>

        {/* Time-of-day buttons */}
        {(["DAWN", "DAY", "DUSK", "NIGHT", "RAIN"] as const).map((mode) => (
          <button
            key={mode}
            onClick={() => onSetClimate(mode)}
            className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold transition-all ${
              climateMode === mode
                ? "bg-sky-500/30 text-sky-300 border border-sky-400/50"
                : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/50"
            }`}
          >
            {mode}
          </button>
        ))}

        {/* Pause clock button */}
        <button
          onClick={onToggleClockPause}
          className="px-2 py-0.5 rounded text-[10px] font-mono text-slate-400 hover:text-slate-200 bg-slate-800/40 hover:bg-slate-800"
        >
          {isClockPaused ? "RESUME" : "PAUSE"}
        </button>

        {/* Mode Pill */}
        <span className="px-1.5 py-0.5 rounded text-[9px] font-mono text-cyan-400 bg-cyan-950/60 border border-cyan-500/30 font-bold">
          LIVE
        </span>
      </div>

      {/* Right: Simulation & View Controls */}
      <div className="flex items-center gap-2">
        {/* Feed Document Button */}
        <button
          onClick={onFeedDocument}
          disabled={isDelivering}
          className={`px-4 py-1.5 rounded-xl text-xs font-mono font-bold flex items-center gap-2 shadow-lg transition-all ${
            isDelivering
              ? "bg-slate-800 text-slate-400 border border-slate-700 cursor-not-allowed"
              : "bg-gradient-to-r from-sky-500 to-indigo-600 hover:from-sky-400 hover:to-indigo-500 text-white shadow-sky-600/30"
          }`}
        >
          <span className="w-2 h-2 rounded-full bg-cyan-300 animate-ping" />
          <span>{isDelivering ? "DELIVERING..." : "PLAY: FEED DOCUMENT"}</span>
        </button>

        {/* View Switch Button */}
        <button
          onClick={onToggleView}
          className="px-3 py-1.5 rounded-xl bg-slate-900/80 hover:bg-slate-800/90 border border-slate-700/80 text-xs font-mono text-slate-200 font-bold shadow-lg transition-all flex items-center gap-1.5"
        >
          <span>{viewMode === "EXTERIOR" ? "VIEW INTERIOR" : "VIEW EXTERIOR"}</span>
        </button>

        {/* Pause Simulation Button */}
        <button
          onClick={onTogglePlay}
          className="px-3 py-1.5 rounded-xl bg-slate-900/80 hover:bg-slate-800/90 border border-slate-700/80 text-xs font-mono text-slate-300 font-bold shadow-lg transition-all"
        >
          {isPlaying ? "PAUSE" : "RESUME"}
        </button>
      </div>
    </header>
  );
};
