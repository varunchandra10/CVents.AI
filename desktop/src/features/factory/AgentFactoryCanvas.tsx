import { FC, useEffect, useRef, memo } from "react";
import { initFactoryEngine } from "./engine/factoryCore";

interface AgentFactoryCanvasProps {
  onViewArtifacts?: () => void;
}

export const AgentFactoryCanvas: FC<AgentFactoryCanvasProps> = memo(({ onViewArtifacts }) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const onViewArtifactsRef = useRef(onViewArtifacts);
  onViewArtifactsRef.current = onViewArtifacts;

  useEffect(() => {
    const container = containerRef.current;
    const canvas = canvasRef.current || (container ? container.querySelector<HTMLCanvasElement>("#factoryCanvas") : null);
    if (!container || !canvas) return;

    const cleanup = initFactoryEngine(container, canvas, {
      onViewArtifacts: () => onViewArtifactsRef.current?.(),
    });

    return () => {
      cleanup();
    };
  }, []); // Strictly mount engine once - prevent re-init when parent toggles UI/terminal drawer!

  // Read saved weather data synchronously to prevent any FOUC / flash of default weather on reload
  let initialLocation = "LOCATING AREA...";
  let initialConditionText = "--°C CLEAR";
  let initialIsRain = false;
  try {
    const savedStr = typeof window !== 'undefined' ? localStorage.getItem("user_live_area") : null;
    if (savedStr) {
      const parsed = JSON.parse(savedStr);
      if (parsed) {
        if (parsed.name) initialLocation = parsed.name.toUpperCase();
        if (parsed.condition === "RAIN") {
          initialIsRain = true;
          initialConditionText = `${parsed.temp ?? 26}°C RAIN`;
        } else if (parsed.condition === "CLEAR") {
          initialConditionText = `${parsed.temp ?? 26}°C CLEAR`;
        }
      }
    }
  } catch (e) {}

  const now = new Date();
  const days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const initialDateStr = `${days[now.getDay()]}, ${now.getDate()} ${months[now.getMonth()]}`;
  let hrs = now.getHours();
  const ampm = hrs >= 12 ? "PM" : "AM";
  hrs = hrs % 12 || 12;
  const mins = now.getMinutes().toString().padStart(2, "0");
  const initialTimeStr = `${hrs}:${mins} ${ampm}`;

  const rainIconSvg = (
    <svg stroke="currentColor" fill="currentColor" strokeWidth="0" version="1.2" viewBox="0 0 24 24" className="w-5 h-5 text-cyan-400 animate-pulse filter drop-shadow-[1px_1px_0_rgba(0,0,0,1)]" height="1em" width="1em" xmlns="http://www.w3.org/2000/svg">
      <g>
        <path d="M15 22c-.552 0-1-.447-1-1v-6c0-.553.448-1 1-1s1 .447 1 1v6c0 .553-.448 1-1 1zM9 22c-.552 0-1-.447-1-1v-6c0-.553.448-1 1-1s1 .447 1 1v6c0 .553-.448 1-1 1zM12 24c-.552 0-1-.447-1-1v-6c0-.553.448-1 1-1s1 .447 1 1v6c0 .553-.448 1-1 1zM6 18c-2.206 0-4-1.794-4-4 0-1.861 1.277-3.429 3.001-3.874l-.001-.126c0-3.309 2.691-6 6-6 2.587 0 4.824 1.639 5.65 4.015 2.936-.244 5.35 2.113 5.35 4.985 0 2.241-1.507 4.223-3.666 4.819-.535.146-1.083-.166-1.23-.697-.147-.532.165-1.083.698-1.23 1.294-.358 2.198-1.547 2.198-2.892 0-1.654-1.346-3-3-3-.242 0-.499.041-.811.13l-1.074.306-.185-1.102c-.326-1.932-1.978-3.334-3.93-3.334-2.206 0-4 1.794-4 4 0 .272.027.545.082.808l.248 1.202-1.422-.016c-1.011.006-1.908.903-1.908 2.006s.897 2 2 2c.552 0 1 .447 1 1s-.448 1-1 1z"></path>
      </g>
    </svg>
  );

  const sunnyIconSvg = (
    <svg stroke="currentColor" fill="currentColor" strokeWidth="0" role="img" viewBox="0 0 24 24" className="w-5 h-5 text-amber-500 filter drop-shadow-[1px_1px_0_rgba(0,0,0,1)]" height="1em" width="1em" xmlns="http://www.w3.org/2000/svg">
      <path d="M6.74 6.772a7.436 7.436 0 0 1 10.519 0 7.432 7.432 0 0 1 0 10.515 7.436 7.436 0 0 1-10.52 0c-2.904-2.905-2.904-7.64 0-10.515M12 20.337c-4.59 0-8.338-3.747-8.338-8.337s3.748-8.308 8.338-8.308c4.591 0 8.31 3.748 8.31 8.308 0 4.619-3.719 8.337-8.31 8.337zm12-8.366L21.27 9.5l1.103-3.514-3.603-.784-.784-3.602-3.515 1.133L11.97.004l-2.47 2.73L5.986 1.63 5.2 5.231l-3.602.785 1.133 3.515L0 12.03l2.732 2.47-1.105 3.514 3.603.784.784 3.603 3.516-1.134 2.5 2.731 2.468-2.73 3.516 1.103.785-3.602 3.603-.813-1.134-3.515L24 11.97z"></path>
    </svg>
  );

  return (
    <div ref={containerRef} className="w-full h-full relative flex flex-col bg-[#050811] overflow-hidden select-none font-sans">
      <main className="w-full h-full relative overflow-hidden flex-1">
    <canvas id="factoryCanvas" ref={canvasRef} className="w-full h-full block"></canvas>

    {/*  Top-Left Brand Logo / Name  */}
    <div className="absolute top-4 left-4 z-30 font-pixel select-none flex items-center gap-2">
      <div className="w-2 h-2 rounded-none bg-emerald-400 animate-pulse shadow-[1px_1px_0px_rgba(0,0,0,1)]"></div>
      <span className="font-bold text-sky-200 tracking-wider text-sm drop-shadow-[1px_1px_0_rgba(0,0,0,1)]">
        CVents
      </span>
    </div>

    {/*  Dynamic Climate & Time-of-Day Control Widget in Top-Right Corner  */}
    {/*  Top-Right UI: Unboxed Floating Pixelated [[date], [time], [weather Icon]] and link icon  */}
    <div className="absolute top-4 right-4 z-30 font-pixel text-xs select-none flex flex-col items-end">
      {/*  Total Bar Section: [DATE] [TIME] [ICON] [LINK]  */}
      <div className="flex items-center gap-2.5">
        <span id="headerLiveDate" className="font-bold text-sky-200 tracking-wider text-[11px] drop-shadow-[1px_1px_0_rgba(0,0,0,1)]">{initialDateStr}</span>
        <span className="text-sky-500/80 drop-shadow-[1px_1px_0_rgba(0,0,0,1)] font-bold">|</span>
        <span id="headerLiveTime" className="font-bold text-cyan-300 text-[11px] drop-shadow-[1px_1px_0_rgba(0,0,0,1)]">{initialTimeStr}</span>
        <span className="text-sky-500/80 drop-shadow-[1px_1px_0_rgba(0,0,0,1)] font-bold">|</span>
        <span id="headerWeatherIconContainer" className="flex items-center justify-center cursor-pointer hover:scale-110 transition-transform" title="Live Weather Atmosphere (Click to toggle Rain)">
          {initialIsRain ? rainIconSvg : sunnyIconSvg}
        </span>
        <button id="btnOpenWeatherModal" title="Open Weather & Location Details" className="text-sky-400 hover:text-cyan-200 transition-colors cursor-pointer flex items-center p-0.5 ml-0.5 bg-transparent border-0 drop-shadow-[1px_1px_0_rgba(0,0,0,1)]">
          <svg stroke="currentColor" fill="none" strokeWidth="2" viewBox="0 0 24 24" strokeLinecap="round" strokeLinejoin="round" className="w-3.5 h-3.5 text-sky-400 hover:text-cyan-200 transition-colors" height="1em" width="1em" xmlns="http://www.w3.org/2000/svg"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path><polyline points="15 3 21 3 21 9"></polyline><line x1="10" y1="14" x2="21" y2="3"></line></svg>
        </button>
      </div>

      {/*  Weather & Location Details Modal (Boxed like modal UI - Pixel/Voxel UI directly below the total section)  */}
      <div id="weatherModal" className="hidden mt-2 z-40 w-64 bg-slate-900/95 border-2 border-sky-500/60 shadow-[3px_3px_0px_0px_rgba(2,6,23,0.95)] rounded-none p-3 backdrop-blur-md font-pixel text-xs transition-all duration-200 flex flex-col gap-2 select-none">
        {/*  Modal Header  */}
        <div className="flex items-center justify-between pb-1.5 border-b-2 border-slate-800/90 text-xs">
          <div className="flex items-center gap-1.5">
            <div className="w-1.5 h-1.5 bg-emerald-400 animate-pulse shadow-[1px_1px_0px_rgba(0,0,0,1)]"></div>
            <span className="font-bold text-sky-300 tracking-wider text-[11px] drop-shadow-[1px_1px_0_rgba(0,0,0,1)]">WEATHER & LOCATION</span>
          </div>
          <button id="btnCloseWeatherModal" className="text-slate-400 hover:text-white font-bold cursor-pointer text-sm leading-none px-1.5 py-0.5 rounded-none hover:bg-slate-800 transition-colors">{"\u00D7"}</button>
        </div>

        {/*  1. Location, weather icon  */}
        <div className="flex items-center justify-between text-xs text-slate-200">
          <div className="flex items-center gap-1.5 min-w-0 pr-2">
            <svg className="w-3.5 h-3.5 text-emerald-400 shrink-0 filter drop-shadow-[1px_1px_0_rgba(0,0,0,1)]" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z"></path><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z"></path></svg>
            <span id="liveAreaName" className="font-bold text-sky-300 tracking-wider text-[11px] truncate drop-shadow-[1px_1px_0_rgba(0,0,0,1)]">{initialLocation}</span>
          </div>
          <span id="modalWeatherIconContainer" className="shrink-0 flex items-center justify-center p-1 rounded-none bg-slate-800/90 border border-slate-700/60 shadow-[1px_1px_0px_rgba(0,0,0,1)]">
            {initialIsRain ? rainIconSvg : sunnyIconSvg}
          </span>
        </div>

        {/*  2. Weather degrees  */}
        <div className="flex items-center justify-between text-xs">
          <span className="text-slate-400 text-[11px] drop-shadow-[1px_1px_0_rgba(0,0,0,1)]">Temperature:</span>
          <span id="liveWeatherCondition" className="font-bold text-amber-300 tracking-wide cursor-pointer hover:underline bg-slate-800/70 px-2 py-0.5 rounded-none border border-slate-700/50 text-[11px] drop-shadow-[1px_1px_0_rgba(0,0,0,1)] shadow-[1px_1px_0px_rgba(0,0,0,1)]" title="Click to toggle RAIN / CLEAR">{initialConditionText}</span>
        </div>

        {/*  3. sync & 4. set area  */}
        <div className="pt-1.5 flex items-center justify-between text-[11px] border-t-2 border-slate-800/80">
          <button id="btnGpsSync" title="Sync with Device GPS" className="flex items-center gap-1.5 text-sky-400 hover:text-sky-300 transition-colors cursor-pointer bg-transparent border-0 p-0 font-bold text-[10px] drop-shadow-[1px_1px_0_rgba(0,0,0,1)]">
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"></path></svg>
            <span>Sync GPS</span>
          </button>
          <button id="btnOpenAreaModal" title="Type your exact city/area" className="flex items-center gap-1.5 text-slate-300 hover:text-slate-100 transition-colors cursor-pointer bg-transparent border-0 p-0 font-bold text-[10px] drop-shadow-[1px_1px_0_rgba(0,0,0,1)]">
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z"></path></svg>
            <span>Set Area</span>
            <svg stroke="currentColor" fill="none" strokeWidth="2" viewBox="0 0 24 24" strokeLinecap="round" strokeLinejoin="round" className="w-3 h-3 text-sky-400 hover:text-cyan-200 transition-colors" height="1em" width="1em" xmlns="http://www.w3.org/2000/svg"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path><polyline points="15 3 21 3 21 9"></polyline><line x1="10" y1="14" x2="21" y2="3"></line></svg>
          </button>
        </div>
      </div>
    </div>



    {/*  Live Area Selection Modal  */}
    <div id="areaModal" className="hidden fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80 backdrop-blur-sm font-pixel">
      <div className="relative w-full max-w-sm bg-slate-900/95 border-2 border-sky-500/60 shadow-[3px_3px_0px_0px_rgba(2,6,23,0.95)] rounded-none p-5 backdrop-blur-md flex flex-col gap-3.5 text-xs">
        <div className="flex items-center justify-between border-b-2 border-slate-800 pb-2.5">
          <span className="font-bold text-sky-300 tracking-wider">SET LIVE WEATHER AREA</span>
          <button id="btnCloseAreaModal" className="text-slate-400 hover:text-white font-bold cursor-pointer">{"\u2715"}</button>
        </div>
        <div className="text-[11px] text-slate-300">
          Enter your current town, city, or neighborhood:
        </div>
        <div className="flex gap-2">
          <input id="inputAreaSearch" type="text" placeholder="e.g. Warangal, Bengaluru, Dallas..." className="flex-1 px-3 py-1.5 rounded-none bg-slate-800 border border-slate-700 text-slate-100 text-xs font-pixel focus:border-sky-400 focus:outline-none" />
          <button id="btnSaveArea" className="px-3 py-1.5 rounded-none bg-sky-600 hover:bg-sky-500 text-white font-bold text-xs cursor-pointer shadow-[1px_1px_0px_rgba(0,0,0,1)]">
            SAVE
          </button>
        </div>
        <div className="flex items-center justify-between text-[10px] text-slate-400 pt-1 border-t border-slate-800/60">
          <button id="btnUseGpsModal" className="hover:text-sky-300 underline cursor-pointer">Use Precise Device GPS</button>
          <button id="btnResetIpModal" className="hover:text-amber-300 underline cursor-pointer">Auto-Detect via IP</button>
        </div>
      </div>
    </div>



    
    {/*  Deliverables Inspector Modal (Displayed when user clicks on shelf documents)  */}
    <div id="deliverablesModal" className="hidden absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 z-50 w-[92%] max-w-lg bg-slate-900/95 border border-emerald-500/50 shadow-2xl shadow-emerald-950/70 rounded-2xl p-6 backdrop-blur-md flex flex-col gap-4 animate-in fade-in duration-300">
      {/*  Modal Header  */}
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl bg-emerald-500/20 border border-emerald-400/50 flex items-center justify-center text-emerald-400 font-mono font-bold text-sm">
            {"\u2713"}
          </div>
          <div>
            <div className="text-xs font-bold text-emerald-300 font-mono tracking-wider flex items-center gap-2">
              PROCESSED DELIVERABLES
              <span id="modalAtsScoreBadge" className="text-[9px] bg-emerald-500/20 text-emerald-400 border border-emerald-500/40 px-1.5 py-0.5 rounded font-mono">ATS 93% MATCH</span>
            </div>
            <div id="modalStatusSub" className="text-[11px] text-slate-400">Archived on Master Wooden Shelf {"\u2022"} Ready for Application</div>
          </div>
        </div>
        <button id="btnCloseModal" className="text-slate-400 hover:text-white text-sm font-mono px-2 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 cursor-pointer">
          {"\u00D7"}
        </button>
      </div>

      {/*  File 1: Resume (.docx & .pdf)  */}
      <div className="p-3.5 rounded-xl bg-slate-800/50 border border-blue-500/40 hover:border-blue-400/70 transition-all flex items-start gap-3.5">
        <div className="w-10 h-10 rounded-lg bg-blue-600/20 border border-blue-500/60 flex flex-col items-center justify-center text-blue-400 font-mono font-bold text-xs shrink-0">
          <span className="text-[10px] text-blue-300 font-bold">DOC</span>
          <span className="text-[8px] text-blue-400">.docx</span>
        </div>
        <div className="flex-1 min-w-0">
          <div className="text-xs font-bold text-slate-100 font-mono truncate" id="modalDocxName">
            Kola_varun_chandra_Senior_Backend_Engineer_Google.docx
          </div>
          <div className="text-[11px] text-slate-400 mt-1 leading-relaxed">
            Tailored ATS-friendly resume formatted with standard section headings, non-AI human phrasing, and verified XYZ quantified metrics.
          </div>
          <div className="mt-2.5 flex items-center gap-2 flex-wrap">
            <button id="btnDownloadDocx" className="px-3 py-1 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-mono text-[10px] font-bold shadow-md shadow-blue-950/40 flex items-center gap-1.5 cursor-pointer">
              <span>{"\u2B07"}</span>
              <span>DOWNLOAD .DOCX</span>
            </button>
            <button id="btnDownloadPdf" className="px-3 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-mono text-[10px] font-bold shadow-md shadow-emerald-950/40 flex items-center gap-1.5 cursor-pointer">
              <span>{"\u2B07"}</span>
              <span>DOWNLOAD .PDF</span>
            </button>
            <span id="modalDocxScore" className="text-[9px] text-emerald-400 font-mono">ATS Verified (93%)</span>
          </div>
        </div>
      </div>

      {/*  File 2: Audit & Tailoring Report (.md)  */}
      <div className="p-3.5 rounded-xl bg-slate-800/50 border border-amber-500/40 hover:border-amber-400/70 transition-all flex items-start gap-3.5">
        <div className="w-10 h-10 rounded-lg bg-amber-600/20 border border-amber-500/60 flex flex-col items-center justify-center text-amber-400 font-mono font-bold text-xs shrink-0">
          <span className="text-[10px] text-amber-300 font-bold">RPT</span>
          <span className="text-[8px] text-amber-400">.md</span>
        </div>
        <div className="flex-1 min-w-0">
          <div className="text-xs font-bold text-slate-100 font-mono truncate" id="modalTxtName">
            Delivery_Report_Kola_Varun_Chandra.md
          </div>
          <div className="text-[11px] text-slate-400 mt-1 leading-relaxed">
            Full delivery audit report: Independent verification results, zero table/textbox checks, exact metric checks, and requirement coverage.
          </div>
          <div className="mt-2.5 flex items-center gap-2">
            <button id="btnDownloadTxt" className="px-3 py-1 rounded-lg bg-amber-600 hover:bg-amber-500 text-white font-mono text-[10px] font-bold shadow-md shadow-amber-950/40 flex items-center gap-1.5 cursor-pointer">
              <span>{"\u2B07"}</span>
              <span>DOWNLOAD AUDIT REPORT</span>
            </button>
            <span id="modalReportStatus" className="text-[9px] text-amber-300 font-mono">Audit: PASSED</span>
          </div>
        </div>
      </div>

      {/* File 3: Cover Letter (.docx & .pdf) (Dynamically shown when cover letter requested) */}
      <div id="modalCoverLetterCard" className="hidden p-3.5 rounded-xl bg-slate-800/50 border border-purple-500/40 hover:border-purple-400/70 transition-all flex items-start gap-3.5">
        <div className="w-10 h-10 rounded-lg bg-purple-600/20 border border-purple-500/60 flex flex-col items-center justify-center text-purple-400 font-mono font-bold text-xs shrink-0">
          <span className="text-[10px] text-purple-300 font-bold">DOC</span>
          <span className="text-[8px] text-purple-400">.docx</span>
        </div>
        <div className="flex-1 min-w-0">
          <div className="text-xs font-bold text-slate-100 font-mono truncate" id="modalCoverLetterName">
            Cover_Letter_Kola_Varun_Chandra.docx
          </div>
          <div className="text-[11px] text-slate-400 mt-1 leading-relaxed">
            Tailored, authentic 3-paragraph technical cover letter citing verified evidence from local project markdown files.
          </div>
          <div className="mt-2.5 flex items-center gap-2 flex-wrap">
            <button id="btnDownloadCoverLetterDocx" className="px-3 py-1 rounded-lg bg-purple-600 hover:bg-purple-500 text-white font-mono text-[10px] font-bold shadow-md shadow-purple-950/40 flex items-center gap-1.5 cursor-pointer">
              <span>{"\u2B07"}</span>
              <span>DOWNLOAD .DOCX</span>
            </button>
            <button id="btnDownloadCoverLetterPdf" className="px-3 py-1 rounded-lg bg-pink-600 hover:bg-pink-500 text-white font-mono text-[10px] font-bold shadow-md shadow-pink-950/40 flex items-center gap-1.5 cursor-pointer">
              <span>{"\u2B07"}</span>
              <span>DOWNLOAD .PDF</span>
            </button>
            <span className="text-[9px] text-purple-300 font-mono">Tailored Cover Letter</span>
          </div>
        </div>
      </div>

      {/*  Modal Footer  */}
      <div className="flex items-center justify-between pt-1 border-t border-slate-800/60 text-[10px] text-slate-500 font-mono">
        <span>Click anywhere on shelf to re-open inspector</span>
        <button id="btnDismissModal" className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white cursor-pointer font-bold">
          CLOSE
        </button>
      </div>
    </div>

    {/*  Factory Wall Live Wi-Fi Router Hover Badge  */}
    <div id="wifiHoverBadge" className="hidden absolute pointer-events-none z-30 px-3 py-1.5 rounded-xl bg-slate-900/95 border border-cyan-400/60 shadow-2xl backdrop-blur-md text-[11px] font-mono text-cyan-300 flex items-center gap-2 transition-opacity duration-200">
      <span id="wifiHoverDot" className="w-2 h-2 rounded-full bg-cyan-400 animate-pulse"></span>
      <span id="wifiHoverText">FACTORY AP-01: ONLINE (WI-FI 6)</span>
    </div>

    {/*  Live System Wi-Fi Router Diagnostics Modal  */}
    <div id="wifiModal" className="hidden fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80 backdrop-blur-sm font-mono">
      <div className="relative w-full max-w-md bg-slate-900/95 border border-cyan-500/40 shadow-2xl shadow-cyan-950/70 rounded-2xl p-5 backdrop-blur-md flex flex-col gap-4 text-xs">
        {/*  Header  */}
        <div className="flex items-center justify-between border-b border-slate-800/90 pb-3">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-cyan-500/20 border border-cyan-400/50 flex items-center justify-center text-cyan-300 font-bold text-xs">
              AP
            </div>
            <div>
              <div className="font-bold text-cyan-300 tracking-wider flex items-center gap-2">
                SYSTEM WI-FI ACCESS POINT
                <span id="wifiModalPulseDot" className="w-2 h-2 rounded-full bg-emerald-400 animate-ping"></span>
              </div>
              <div className="text-[11px] text-slate-400">Model: Industrial AP-802.11ax • Wall Node</div>
            </div>
          </div>
          <button id="btnCloseWifiModal" className="w-7 h-7 rounded-lg hover:bg-slate-800 border border-slate-700/60 text-slate-400 hover:text-slate-100 flex items-center justify-center transition-all cursor-pointer font-bold">
            {"\u2715"}
          </button>
        </div>

        {/*  Live Network Status Card  */}
        <div className="p-3.5 rounded-xl bg-slate-800/60 border border-cyan-500/30 flex flex-col gap-2.5">
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">Connection State:</span>
            <span id="wifiModalStatusBadge" className="font-bold text-emerald-300 bg-emerald-950/70 border border-emerald-500/40 px-2.5 py-0.5 rounded-full flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
              ONLINE (CONNECTED)
            </span>
          </div>
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">System Link Type:</span>
            <span id="wifiModalLinkType" className="text-slate-200 font-semibold">Wi-Fi / 802.11ax (5 GHz)</span>
          </div>
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">Downlink Bandwidth:</span>
            <span id="wifiModalSpeed" className="text-cyan-300 font-bold">10.0 Mbps</span>
          </div>
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">Round-Trip Latency:</span>
            <span id="wifiModalRtt" className="text-amber-300 font-bold">22 ms (EXCELLENT)</span>
          </div>
        </div>

        {/*  Connected Factory Agent Clients  */}
        <div className="flex flex-col gap-1.5">
          <div className="text-[11px] text-slate-400 font-bold tracking-wider">FACTORY MESH CLIENTS (4 BOTS)</div>
          <div className="grid grid-cols-2 gap-2 text-[10px]">
            <div className="p-2 rounded-lg bg-slate-800/40 border border-slate-700/60 flex items-center justify-between">
              <span className="text-sky-300">Parser Bot (A1)</span>
              <span className="text-emerald-400">100%</span>
            </div>
            <div className="p-2 rounded-lg bg-slate-800/40 border border-slate-700/60 flex items-center justify-between">
              <span className="text-purple-300">Retriever Bot (A2)</span>
              <span className="text-emerald-400">98%</span>
            </div>
            <div className="p-2 rounded-lg bg-slate-800/40 border border-slate-700/60 flex items-center justify-between">
              <span className="text-emerald-300">Architect Bot (A3)</span>
              <span className="text-emerald-400">100%</span>
            </div>
            <div className="p-2 rounded-lg bg-slate-800/40 border border-slate-700/60 flex items-center justify-between">
              <span className="text-amber-300">Auditor Bot (A4)</span>
              <span className="text-emerald-400">99%</span>
            </div>
          </div>
        </div>

        {/*  Action Buttons  */}
        <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-800/80">
          <button id="btnTestWifiPing" className="px-3 py-1.5 rounded-lg bg-cyan-600/30 hover:bg-cyan-600/50 text-cyan-200 border border-cyan-400/40 font-bold text-[11px] transition-all cursor-pointer flex items-center gap-1.5">
            <span>{"\u2699"}</span>
            <span>TEST LIVE PING</span>
          </button>
          <button id="btnDismissWifiModal" className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 font-bold text-[11px] transition-all cursor-pointer">
            CLOSE
          </button>
        </div>
      </div>
    </div>

    {/*  Power Substation Hover Badge  */}
    <div id="powerHoverBadge" className="hidden absolute pointer-events-none z-30 px-3 py-1.5 rounded-xl bg-slate-900/95 border border-amber-400/60 shadow-2xl backdrop-blur-md text-[11px] font-mono text-amber-300 flex items-center gap-2 transition-opacity duration-200">
      <span id="powerHoverDot" className="w-2 h-2 rounded-full bg-amber-400 animate-pulse"></span>
      <span id="powerHoverText">SUBSTATION-01: AC GRID (BATTERY 100%)</span>
    </div>

    {/*  Power & Hardware Telemetry Modal  */}
    <div id="powerModal" className="hidden fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80 backdrop-blur-sm font-mono">
      <div className="relative w-full max-w-md bg-slate-900/95 border border-amber-500/40 shadow-2xl shadow-amber-950/70 rounded-2xl p-5 backdrop-blur-md flex flex-col gap-4 text-xs">
        {/*  Header  */}
        <div className="flex items-center justify-between border-b border-slate-800/90 pb-3">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-amber-500/20 border border-amber-400/50 flex items-center justify-center text-amber-300 font-bold text-xs">
              PWR
            </div>
            <div>
              <div className="font-bold text-amber-300 tracking-wider flex items-center gap-2">
                MAIN POWER SUBSTATION & HARDWARE
                <span id="powerModalPulseDot" className="w-2 h-2 rounded-full bg-emerald-400 animate-ping"></span>
              </div>
              <div className="text-[11px] text-slate-400">Node: High-Voltage Transformer & Hardware Telemetry</div>
            </div>
          </div>
          <button id="btnClosePowerModal" className="w-7 h-7 rounded-lg hover:bg-slate-800 border border-slate-700/60 text-slate-400 hover:text-slate-100 flex items-center justify-center transition-all cursor-pointer font-bold">
            {"\u2715"}
          </button>
        </div>

        {/*  Live Battery / Grid Telemetry  */}
        <div className="p-3.5 rounded-xl bg-slate-800/60 border border-amber-500/30 flex flex-col gap-2.5">
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">Power Source:</span>
            <span id="powerModalSourceBadge" className="font-bold text-emerald-300 bg-emerald-950/70 border border-emerald-500/40 px-2.5 py-0.5 rounded-full flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
              AC MAIN GRID (ONLINE)
            </span>
          </div>
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">Battery Level:</span>
            <div className="flex items-center gap-2">
              <div className="w-28 h-3 rounded-full bg-slate-700/80 overflow-hidden border border-slate-600/60 p-0.5">
                <div id="powerModalBattBar" className="h-full rounded-full bg-emerald-400 transition-all duration-500" style={{ width: "100%" }}></div>
              </div>
              <span id="powerModalBattPct" className="text-emerald-300 font-bold">100%</span>
            </div>
          </div>
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">Charging Status:</span>
            <span id="powerModalChargingStatus" className="text-slate-200 font-semibold">Plugged In & Charging</span>
          </div>
        </div>

        {/*  System Hardware Concurrency & Memory  */}
        <div className="flex flex-col gap-1.5">
          <div className="text-[11px] text-slate-400 font-bold tracking-wider">HARDWARE ALLOCATION</div>
          <div className="grid grid-cols-2 gap-2 text-[10px]">
            <div className="p-2.5 rounded-lg bg-slate-800/40 border border-slate-700/60 flex flex-col gap-1">
              <span className="text-slate-400">CPU Thread Pool:</span>
              <span id="powerModalCpuThreads" className="text-cyan-300 font-bold text-xs">16 Cores Active</span>
              <span className="text-[9px] text-slate-500">4 Cores per Agent Station</span>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-800/40 border border-slate-700/60 flex flex-col gap-1">
              <span className="text-slate-400">Device RAM Buffer:</span>
              <span id="powerModalRamBuffer" className="text-purple-300 font-bold text-xs">16 GB Buffer</span>
              <span className="text-[9px] text-slate-500">Document Cache Allocated</span>
            </div>
          </div>
        </div>

        <div className="flex items-center justify-end pt-2 border-t border-slate-800/80">
          <button id="btnDismissPowerModal" className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 font-bold text-[11px] transition-all cursor-pointer">
            CLOSE
          </button>
        </div>
      </div>
    </div>

    {/*  Neural Compute / Ollama Server Hover Badge  */}
    <div id="neuralHoverBadge" className="hidden absolute pointer-events-none z-30 px-3 py-1.5 rounded-xl bg-slate-900/95 border border-purple-400/60 shadow-2xl backdrop-blur-md text-[11px] font-mono text-purple-300 flex items-center gap-2 transition-opacity duration-200">
      <span id="neuralHoverDot" className="w-2 h-2 rounded-full bg-purple-400 animate-pulse"></span>
      <span id="neuralHoverText">NEURAL GATEWAY: OLLAMA / LOCAL AI (STANDBY)</span>
    </div>

    {/*  Neural Compute Server / Local LLM Modal  */}
    <div id="neuralModal" className="hidden fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80 backdrop-blur-sm font-mono">
      <div className="relative w-full max-w-md bg-slate-900/95 border border-purple-500/40 shadow-2xl shadow-purple-950/70 rounded-2xl p-5 backdrop-blur-md flex flex-col gap-4 text-xs">
        {/*  Header  */}
        <div className="flex items-center justify-between border-b border-slate-800/90 pb-3">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-purple-500/20 border border-purple-400/50 flex items-center justify-center text-purple-300 font-bold text-xs">
              AI
            </div>
            <div>
              <div className="font-bold text-purple-300 tracking-wider flex items-center gap-2">
                NEURAL COMPUTE ENGINE
                <span id="neuralModalPulseDot" className="w-2 h-2 rounded-full bg-purple-400 animate-ping"></span>
              </div>
              <div className="text-[11px] text-slate-400">Local LLM & Ollama Agent Inference Gateway</div>
            </div>
          </div>
          <button id="btnCloseNeuralModal" className="w-7 h-7 rounded-lg hover:bg-slate-800 border border-slate-700/60 text-slate-400 hover:text-slate-100 flex items-center justify-center transition-all cursor-pointer font-bold">
            {"\u2715"}
          </button>
        </div>

        {/*  Connection State Card  */}
        <div className="p-3.5 rounded-xl bg-slate-800/60 border border-purple-500/30 flex flex-col gap-2.5">
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">Ollama API Status:</span>
            <span id="neuralModalStatusBadge" className="font-bold text-amber-300 bg-amber-950/70 border border-amber-500/40 px-2.5 py-0.5 rounded-full flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-amber-400"></span>
              STANDBY (OLLAMA OFFLINE)
            </span>
          </div>
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">Active Inference Engine:</span>
            <span id="neuralModalEngineType" className="text-purple-300 font-bold">Built-In Heuristic Agent Model</span>
          </div>
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">Local Endpoint:</span>
            <input id="inputOllamaEndpoint" type="text" value="http://localhost:11434" className="px-2 py-0.5 rounded bg-slate-900 border border-slate-700 text-slate-200 text-[10px] w-44 font-mono" />
          </div>
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">Target Model:</span>
            <select id="selectOllamaModel" className="px-2 py-0.5 rounded bg-slate-900 border border-slate-700 text-slate-200 text-[10px] w-44 font-mono">
              <option value="llama3.2">llama3.2 (Recommended)</option>
              <option value="mistral">mistral:7b</option>
              <option value="qwen2.5">qwen2.5:7b</option>
              <option value="gemma2">gemma2:9b</option>
              <option value="builtin">Built-In Heuristic</option>
            </select>
          </div>
        </div>

        {/*  Real-Time Token Generation Telemetry  */}
        <div className="flex flex-col gap-1.5">
          <div className="text-[11px] text-slate-400 font-bold tracking-wider">PIPELINE AGENT ASSIGNMENTS</div>
          <div className="grid grid-cols-2 gap-2 text-[10px]">
            <div className="p-2 rounded-lg bg-slate-800/40 border border-slate-700/60">
              <div className="text-sky-300 font-bold">Parser Bot:</div>
              <div className="text-slate-400 text-[9px]">NER Keyword Extraction</div>
            </div>
            <div className="p-2 rounded-lg bg-slate-800/40 border border-slate-700/60">
              <div className="text-purple-300 font-bold">Retriever Bot:</div>
              <div className="text-slate-400 text-[9px]">Cosine Embedding Rank</div>
            </div>
            <div className="p-2 rounded-lg bg-slate-800/40 border border-slate-700/60">
              <div className="text-emerald-300 font-bold">Architect Bot:</div>
              <div className="text-slate-400 text-[9px]">STAR Method Re-Writer</div>
            </div>
            <div className="p-2 rounded-lg bg-slate-800/40 border border-slate-700/60">
              <div className="text-amber-300 font-bold">Auditor Bot:</div>
              <div className="text-slate-400 text-[9px]">Semantic ATS Match Scorer</div>
            </div>
          </div>
        </div>

        {/*  Action Buttons  */}
        <div className="flex items-center justify-between pt-2 border-t border-slate-800/80">
          <button id="btnTestOllama" className="px-3 py-1.5 rounded-lg bg-purple-600/30 hover:bg-purple-600/50 text-purple-200 border border-purple-400/40 font-bold text-[11px] transition-all cursor-pointer flex items-center gap-1.5">
            <span>{"\u2699"}</span>
            <span>PING LOCAL OLLAMA</span>
          </button>
          <button id="btnDismissNeuralModal" className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 font-bold text-[11px] transition-all cursor-pointer">
            CLOSE
          </button>
        </div>
      </div>
    </div>

    {/*  Drag & Drop Intake Visual Target Overlay  */}
    <div id="dragDropOverlay" className="hidden absolute inset-0 z-40 bg-sky-950/75 border-4 border-dashed border-sky-400/80 backdrop-blur-sm flex flex-col items-center justify-center gap-3 font-mono pointer-events-none transition-all duration-200">
      <div className="w-16 h-16 rounded-2xl bg-sky-500/20 border-2 border-sky-400 flex items-center justify-center text-sky-300 font-bold text-2xl shadow-2xl animate-bounce">
        {"\u21E9"}
      </div>
      <div className="text-base font-bold text-sky-200 tracking-wider">DROP JOB DESCRIPTION HERE</div>
      <div className="text-xs text-sky-400">Accepts .TXT, .MD, .DOCX, or .PDF (Reads Real Text & Starts Agents)</div>
    </div>

    {/*  Human-in-the-Loop (HITL) Dynamic Clarification Card (Antigravity Question Style)  */}
    <div id="hitlModal" className="hidden absolute top-16 left-1/2 -translate-x-1/2 z-40 w-[92%] max-w-xl bg-slate-900/95 border border-sky-500/40 shadow-2xl shadow-sky-950/70 rounded-2xl p-5 backdrop-blur-md transition-all duration-500 flex flex-col gap-3.5">
      {/*  Header  */}
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-3">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-lg bg-sky-500/20 border border-sky-400/50 flex items-center justify-center text-sky-400 text-xs font-mono font-bold">
            A6
          </div>
          <div>
            <div className="text-xs font-bold text-sky-300 font-mono tracking-wider flex items-center gap-2">
              AGENT 6: HITL INTERVIEWER
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping"></span>
            </div>
            <div className="text-[11px] text-slate-400">Human-in-the-Loop Clarification Engine</div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-[10px] font-mono text-amber-300 bg-amber-950/60 border border-amber-500/40 px-2.5 py-1 rounded-full font-bold">
            ATS MATCH: 84% {"<"} 90%
          </span>
        </div>
      </div>

      {/*  Question Prompt  */}
      <div className="text-xs text-slate-200 leading-relaxed">
        To reach the <strong className="text-emerald-400 font-mono">90%+ ATS threshold</strong>, the JD heavily prioritizes <strong className="text-sky-300 font-mono">Kubernetes (EKS)</strong> and <strong className="text-sky-300 font-mono">Apache Kafka</strong>. How should the agents reflect this in your resume?
      </div>

      {/*  Options  */}
      <div className="flex flex-col gap-2" id="hitlOptionsContainer">
        <label className="hitl-option flex items-start gap-3 p-3 rounded-xl bg-slate-800/60 hover:bg-slate-800 border border-sky-500/50 cursor-pointer transition-all">
          <input type="radio" name="hitlOption" value="CONFIRM_ADD" defaultChecked className="mt-0.5 accent-sky-400 cursor-pointer" />
          <div className="flex-1 text-[11px]">
            <div className="font-bold text-sky-200 flex items-center gap-2">
              <span className="text-[9px] bg-sky-500/20 text-sky-300 px-1.5 py-0.5 rounded font-mono font-semibold">(Recommended)</span>
              [+] Yes, incorporate with project context
            </div>
            <div className="text-slate-400 mt-0.5">Highlight container deployment (Docker/K8s) and stream pub/sub from Project Titan.</div>
          </div>
        </label>

        <label className="hitl-option flex items-start gap-3 p-3 rounded-xl bg-slate-800/40 hover:bg-slate-800/80 border border-slate-700/60 cursor-pointer transition-all">
          <input type="radio" name="hitlOption" value="TRANSFERABLE" className="mt-0.5 accent-sky-400 cursor-pointer" />
          <div className="flex-1 text-[11px]">
            <div className="font-bold text-slate-200">[~] Frame adjacent skills transferably</div>
            <div className="text-slate-400 mt-0.5">Frame RabbitMQ & microservices background as readily transferable to Kafka/K8s.</div>
          </div>
        </label>

        <label className="hitl-option flex items-start gap-3 p-3 rounded-xl bg-slate-800/40 hover:bg-slate-800/80 border border-slate-700/60 cursor-pointer transition-all">
          <input type="radio" name="hitlOption" value="SKIP_HONEST" className="mt-0.5 accent-sky-400 cursor-pointer" />
          <div className="flex-1 text-[11px]">
            <div className="font-bold text-slate-300">[-] Skip these skills (Keep honest gap audit)</div>
            <div className="text-slate-400 mt-0.5">Do not add to resume. Document the gap honestly in ATS_friendly.txt.</div>
          </div>
        </label>
      </div>

      {/*  Action Button  */}
      <div className="flex items-center justify-between pt-1">
        <span className="text-[10px] text-slate-500 font-mono">Anti-Hallucination Safe {"\u2022"} User Confirmed</span>
        <button id="btnHitlConfirm" className="px-5 py-2 rounded-xl bg-gradient-to-r from-sky-600 via-blue-600 to-indigo-600 hover:from-sky-500 hover:to-blue-500 text-white font-mono font-bold text-xs shadow-lg shadow-sky-900/40 border border-sky-400/40 flex items-center gap-2 transition-all active:scale-95 cursor-pointer">
          <span>CONFIRM & RESUME PIPELINE</span>
          <span>{"\u25B6"}</span>
        </button>
      </div>
    </div>
  </main>
    </div>
  );
});
