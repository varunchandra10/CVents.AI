import { FC } from "react";
import { NeuralServerState, PowerTelemetry, SystemNetwork } from "../engine/types";

interface FactoryTooltipsProps {
  isHoveringWifi: boolean;
  isHoveringNeural: boolean;
  isHoveringPower: boolean;
  mousePos: { x: number; y: number };
  network: SystemNetwork;
  neural: NeuralServerState;
  power: PowerTelemetry;
}

export const FactoryTooltips: FC<FactoryTooltipsProps> = ({
  isHoveringWifi,
  isHoveringNeural,
  isHoveringPower,
  mousePos,
  network,
  neural,
  power,
}) => {
  return (
    <>
      {/* Wi-Fi Router Tooltip */}
      {isHoveringWifi && (
        <div
          style={{ left: mousePos.x + 12, top: mousePos.y - 12 }}
          className="pointer-events-none fixed z-40 px-2.5 py-1 rounded-lg bg-slate-900/95 border border-cyan-500/50 text-[10px] font-mono text-cyan-300 shadow-xl backdrop-blur-md flex items-center gap-1.5"
        >
          <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 animate-ping" />
          <span>
            FACTORY AP-01: {network.online ? `ONLINE (${network.ping}ms)` : "OFFLINE"}
          </span>
        </div>
      )}

      {/* Neural Rack Tooltip */}
      {isHoveringNeural && (
        <div
          style={{ left: mousePos.x + 12, top: mousePos.y - 12 }}
          className="pointer-events-none fixed z-40 px-2.5 py-1 rounded-lg bg-slate-900/95 border border-purple-500/50 text-[10px] font-mono text-purple-300 shadow-xl backdrop-blur-md flex items-center gap-1.5"
        >
          <span className="w-1.5 h-1.5 rounded-full bg-purple-400 animate-ping" />
          <span>
            NEURAL COMPUTE: {neural.connected ? `CONNECTED (${neural.activeModel})` : "DISCONNECTED"}
          </span>
        </div>
      )}

      {/* Power Substation Tooltip */}
      {isHoveringPower && (
        <div
          style={{ left: mousePos.x + 12, top: mousePos.y - 12 }}
          className="pointer-events-none fixed z-40 px-2.5 py-1 rounded-lg bg-slate-900/95 border border-amber-500/50 text-[10px] font-mono text-amber-300 shadow-xl backdrop-blur-md flex items-center gap-1.5"
        >
          <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-ping" />
          <span>
            MAIN POWER: {power.acConnected ? "AC GRID" : "BATTERY"} ({power.batteryLevel}% / {power.cpuCores}T /{" "}
            {power.memoryGb}GB)
          </span>
        </div>
      )}
    </>
  );
};
