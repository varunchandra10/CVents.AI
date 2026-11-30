import { FC, useState } from "react";
import { PRESET_AREAS, PresetArea } from "../engine/weather";

interface WeatherAreaModalProps {
  isOpen: boolean;
  currentArea: string;
  onSelectArea: (area: PresetArea) => void;
  onDetectGps: () => void;
  onClose: () => void;
}

export const WeatherAreaModal: FC<WeatherAreaModalProps> = ({
  isOpen,
  currentArea,
  onSelectArea,
  onDetectGps,
  onClose,
}) => {
  const [isDetecting, setIsDetecting] = useState(false);

  if (!isOpen) return null;

  const handleGps = () => {
    setIsDetecting(true);
    onDetectGps();
    setTimeout(() => {
      setIsDetecting(false);
      onClose();
    }, 1500);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/70 backdrop-blur-sm">
      <div className="w-full max-w-md bg-slate-900 border border-slate-700/80 rounded-2xl shadow-2xl p-5 flex flex-col gap-4 text-xs font-mono">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center gap-2">
            <span className="text-amber-400">☀️</span>
            <h3 className="font-bold text-slate-100 text-sm">SELECT FACTORY CLIMATE & LOCATION</h3>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-slate-100 px-2 py-1 rounded bg-slate-800/60 hover:bg-slate-800"
          >
            ✕
          </button>
        </div>

        {/* Current status */}
        <div className="text-slate-400 text-[11px]">
          Syncs dynamic exterior lighting, sunrise, dusk, daylight, and temperature directly with live meteorological data.
          Current Area: <span className="text-sky-300 font-bold">{currentArea}</span>
        </div>

        {/* GPS Auto-detect button */}
        <button
          onClick={handleGps}
          disabled={isDetecting}
          className="w-full py-2.5 px-4 rounded-xl bg-gradient-to-r from-sky-600 to-indigo-600 hover:from-sky-500 hover:to-indigo-500 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-lg shadow-sky-600/30 transition-all"
        >
          <span className="font-mono text-xs">[GPS]</span>
          <span>{isDetecting ? "DETECTING LIVE POSITION..." : "DETECT MY EXACT GPS LOCATION"}</span>
        </button>

        <div className="text-[10px] text-slate-500 uppercase tracking-wider font-bold">OR SELECT POPULAR TECH HUBS</div>

        {/* Presets Grid */}
        <div className="grid grid-cols-2 gap-2">
          {PRESET_AREAS.map((preset) => (
            <button
              key={preset.name}
              onClick={() => {
                onSelectArea(preset);
                onClose();
              }}
              className={`p-2.5 rounded-xl border text-left flex flex-col gap-0.5 transition-all ${
                currentArea.includes(preset.name.split(",")[0])
                  ? "bg-sky-950/70 border-sky-500/70 text-sky-200"
                  : "bg-slate-950/50 hover:bg-slate-800/80 border-slate-800 text-slate-300"
              }`}
            >
              <span className="font-bold text-[11px]">{preset.name}</span>
              <span className="text-[9px] text-slate-500 font-mono">
                {preset.lat.toFixed(2)}°, {preset.lon.toFixed(2)}°
              </span>
            </button>
          ))}
        </div>

        {/* Footer */}
        <div className="flex justify-end pt-1">
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 transition-all"
          >
            CANCEL
          </button>
        </div>
      </div>
    </div>
  );
};
