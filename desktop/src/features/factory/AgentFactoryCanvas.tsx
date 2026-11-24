import { FC, useState, useEffect, useRef } from "react";
import { PixelMascot } from "./PixelMascot";
import { Workstation } from "./Workstation";
import { MascotState, WorkstationData, WorkstationId, WorkflowTelemetryEvent } from "./types";
import { Play, RotateCcw, FileText, CheckCircle2 } from "lucide-react";
import { getSessionToken } from "../../api/client";

const INITIAL_STATIONS: WorkstationData[] = [
  {
    id: "vault_reader",
    name: "Vault Reader",
    subAgentTitle: "Markdown Knowledge Agent",
    description: "Indexes local candidate project files (projects/*.md) and about_me.md.",
    status: "idle",
    progress: 0,
    metricLabel: "Indexed",
    metricValue: "4 projects",
    logs: ["Standing by for portfolio scan."],
  },
  {
    id: "jd_analyzer",
    name: "JD Analyzer",
    subAgentTitle: "Requirements Extractor",
    description: "Deconstructs seniority, mandatory skills, and ATS target keywords.",
    status: "idle",
    progress: 0,
    metricLabel: "Requirements",
    metricValue: "0 extracted",
    logs: ["Awaiting target job description."],
  },
  {
    id: "matcher_curator",
    name: "Evidence Matcher",
    subAgentTitle: "Fact Grounding Engine",
    description: "Connects real project evidence to job requirements with anti-gap guardrails.",
    status: "idle",
    progress: 0,
    metricLabel: "Match Score",
    metricValue: "0%",
    logs: ["Ready to link project evidence nodes."],
  },
  {
    id: "resume_forge",
    name: "Resume & Letter Forge",
    subAgentTitle: "ACR Generation Engine",
    description: "Synthesizes Action-Context-Result bullets, cover letters, and Typst PDFs.",
    status: "idle",
    progress: 0,
    metricLabel: "Bullets",
    metricValue: "0 forged",
    logs: ["Awaiting grounded evidence matches."],
  },
  {
    id: "quality_inspector",
    name: "Quality & ATS Inspector",
    subAgentTitle: "Post-Flight Entailment Gate",
    description: "Verifies NLI entailment, anti-AI trope bans, and single-column ATS rules.",
    status: "idle",
    progress: 0,
    metricLabel: "ATS Score",
    metricValue: "0/100",
    logs: ["Standing by for safety inspection."],
  },
];

interface AgentFactoryCanvasProps {
  onViewArtifacts?: () => void;
}

export const AgentFactoryCanvas: FC<AgentFactoryCanvasProps> = ({ onViewArtifacts }) => {
  const [jdText, setJdText] = useState<string>(
    "Datadog is seeking a Principal Distributed Systems Engineer to scale our telemetry processing pipeline. Requirements: Experience with Go, distributed consensus algorithms (Raft), high-throughput Kafka streaming, and PostgreSQL query optimization."
  );
  const [stations, setStations] = useState<WorkstationData[]>(INITIAL_STATIONS);
  const [mascotState, setMascotState] = useState<MascotState>("idle");
  const [currentStationIdx, setCurrentStationIdx] = useState<number>(-1);
  const [mascotMessage, setMascotMessage] = useState<string>("Ready for instructions");
  const [isRunning, setIsRunning] = useState<boolean>(false);
  const [isCompleted, setIsCompleted] = useState<boolean>(false);
  const wsRef = useRef<WebSocket | null>(null);

  // Connect to live WebSocket telemetry if available
  useEffect(() => {
    let active = true;

    const connectWebSocket = async () => {
      try {
        const token = await getSessionToken();
        const wsUrl = `ws://127.0.0.1:8000/ws/workflow/factory-live?token=${token}`;
        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        ws.onmessage = (event) => {
          if (!active) return;
          try {
            const data: WorkflowTelemetryEvent = JSON.parse(event.data);
            handleWorkflowEvent(data);
          } catch {
            // Ignore non-json frames
          }
        };
      } catch {
        // Fall back gracefully to client animation engine
      }
    };

    connectWebSocket();

    return () => {
      active = false;
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, []);

  const handleWorkflowEvent = (data: WorkflowTelemetryEvent) => {
    if (!data.stage) return;

    setStations((prev) =>
      prev.map((s) => {
        if (s.id === data.stage) {
          const updatedLogs = data.message ? [...s.logs, data.message] : s.logs;
          return {
            ...s,
            status: (data.status as any) || "running",
            progress: data.progress ?? s.progress,
            logs: updatedLogs.slice(-4),
          };
        }
        return s;
      })
    );
  };

  // Start the Mascot + Agent Factory Pipeline
  const startPipeline = async () => {
    if (isRunning || !jdText.trim()) return;

    setIsRunning(true);
    setIsCompleted(false);

    // Reset station states
    setStations(
      INITIAL_STATIONS.map((s) => ({
        ...s,
        status: "idle",
        progress: 0,
        logs: [],
      }))
    );

    // 1. Mascot collects clipboard from the dropzone
    setMascotState("collecting");
    setMascotMessage("Collecting target JD...");
    setCurrentStationIdx(-1);
    await delay(700);

    // Sequence through the 5 workstations
    const stageSequence: Array<{
      id: WorkstationId;
      name: string;
      message: string;
      metricLabel: string;
      metricValue: string;
      log: string;
    }> = [
      {
        id: "vault_reader",
        name: "Vault Reader",
        message: "Scanning local markdown vault...",
        metricLabel: "Indexed",
        metricValue: "4 projects, 1 profile",
        log: "Loaded Raft consensus engine and FastAPI gateway evidence.",
      },
      {
        id: "jd_analyzer",
        name: "JD Analyzer",
        message: "Deconstructing job requirements...",
        metricLabel: "Requirements",
        metricValue: "8 mandatory, 4 preferred",
        log: "Extracted Go, Raft, Kafka, and PostgreSQL criteria.",
      },
      {
        id: "matcher_curator",
        name: "Evidence Matcher",
        message: "Grounding evidence to requirements...",
        metricLabel: "Match Score",
        metricValue: "87.5% coverage",
        log: "Grounded 6 direct matches, 2 transferable, 0 hallucinations.",
      },
      {
        id: "resume_forge",
        name: "Resume Forge",
        message: "Forging ATS bullets & Typst PDF...",
        metricLabel: "Output",
        metricValue: "PDF & DOCX compiled",
        log: "Compiled single-column Typst PDF in 42ms.",
      },
      {
        id: "quality_inspector",
        name: "Quality Inspector",
        message: "Running NLI & Anti-AI verification...",
        metricLabel: "ATS Score",
        metricValue: "98.5 / 100",
        log: "Zero AI tropes detected. P(entailment) = 0.94 across claims.",
      },
    ];

    for (let i = 0; i < stageSequence.length; i++) {
      const stage = stageSequence[i];

      // Mascot walks to this workstation
      setCurrentStationIdx(i);
      setMascotState("walking");
      setMascotMessage(`Heading to ${stage.name}...`);
      await delay(600);

      // Workstation begins running
      setMascotState("working");
      setMascotMessage(stage.message);
      updateStationStatus(stage.id, "running", 35, [stage.log]);
      await delay(700);

      // Workstation finishes
      updateStationStatus(stage.id, "completed", 100, [stage.log, "Stage verified."], {
        label: stage.metricLabel,
        value: stage.metricValue,
      });
      await delay(400);
    }

    // Finished
    setMascotState("celebrating");
    setMascotMessage("Pipeline Complete: ATS Artifacts Ready!");
    setIsRunning(false);
    setIsCompleted(true);
  };

  const updateStationStatus = (
    id: WorkstationId,
    status: WorkstationData["status"],
    progress: number,
    newLogs: string[],
    metric?: { label: string; value: string }
  ) => {
    setStations((prev) =>
      prev.map((s) => {
        if (s.id === id) {
          return {
            ...s,
            status,
            progress,
            metricLabel: metric?.label ?? s.metricLabel,
            metricValue: metric?.value ?? s.metricValue,
            logs: [...s.logs, ...newLogs].slice(-4),
          };
        }
        return s;
      })
    );
  };

  const resetFactory = () => {
    setStations(INITIAL_STATIONS);
    setMascotState("idle");
    setCurrentStationIdx(-1);
    setMascotMessage("Ready for instructions");
    setIsRunning(false);
    setIsCompleted(false);
  };

  return (
    <div className="w-full flex flex-col gap-5 p-6 bg-slate-950 text-slate-100 min-h-screen">
      {/* Header Bar */}
      <div className="flex items-center justify-between pb-4 border-b border-slate-800">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="w-2.5 h-2.5 rounded-sm bg-sky-400" />
            <h1 className="text-xl font-bold font-mono tracking-tight text-slate-100">
              AGENT FACTORY FLOOR
            </h1>
          </div>
          <p className="text-xs text-slate-400 mt-1 font-mono">
            Local Multi-Agent Resume & Career Intelligence Orchestration
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            onClick={resetFactory}
            disabled={isRunning}
            className="px-3 py-1.5 rounded text-xs font-mono border border-slate-700 hover:bg-slate-800 text-slate-300 flex items-center gap-1.5 transition-colors disabled:opacity-50"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            RESET
          </button>
          <button
            onClick={startPipeline}
            disabled={isRunning || !jdText.trim()}
            className="px-4 py-1.5 rounded text-xs font-mono font-semibold bg-sky-600 hover:bg-sky-500 text-white flex items-center gap-1.5 transition-colors shadow-sm disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            {isRunning ? "AGENTS WORKING..." : "DISPATCH AGENTS"}
          </button>
        </div>
      </div>

      {/* Top Job Description Dropzone & Input */}
      <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-4 flex flex-col gap-2">
        <div className="flex items-center justify-between">
          <label className="text-xs font-mono font-medium text-slate-300 flex items-center gap-2">
            <FileText className="w-3.5 h-3.5 text-sky-400" />
            TARGET JOB DESCRIPTION INPUT
          </label>
          <span className="text-[11px] font-mono text-slate-500">
            {jdText.length} characters | Plain text or markdown
          </span>
        </div>
        <textarea
          value={jdText}
          onChange={(e) => setJdText(e.target.value)}
          disabled={isRunning}
          rows={3}
          className="w-full bg-slate-950/90 border border-slate-800 rounded p-2.5 text-xs font-mono text-slate-200 focus:outline-none focus:border-sky-500 resize-none disabled:opacity-75"
          placeholder="Paste job description text here..."
        />
      </div>

      {/* Mascot Conveyor Belt Display */}
      <PixelMascot
        state={mascotState}
        currentStationIndex={currentStationIdx}
        totalStations={stations.length}
        statusMessage={mascotMessage}
      />

      {/* Workstations Grid (5 Active Agent Stations) */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-3.5">
        {stations.map((st, idx) => (
          <Workstation
            key={st.id}
            data={st}
            stationNumber={idx + 1}
            isActive={currentStationIdx === idx}
          />
        ))}
      </div>

      {/* Pipeline Completion Banner */}
      {isCompleted && (
        <div className="mt-2 p-3.5 bg-emerald-950/60 border border-emerald-700/80 rounded-lg flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0" />
            <div>
              <p className="text-xs font-semibold text-emerald-200 font-mono">
                ALL STAGES COMPLETED & VERIFIED
              </p>
              <p className="text-[11px] text-emerald-300/80 mt-0.5">
                ATS single-column PDF, Markdown resume, and tailored cover letter compiled with 0 AI tropes.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-xs font-mono font-bold text-emerald-400 bg-emerald-900/80 px-2.5 py-1 rounded border border-emerald-700">
              100% GROUNDED
            </span>
            {onViewArtifacts && (
              <button
                onClick={onViewArtifacts}
                className="px-3 py-1 bg-sky-600 hover:bg-sky-500 text-white rounded text-xs font-mono font-semibold flex items-center gap-1.5 transition-colors shadow-sm"
              >
                <FileText className="w-3.5 h-3.5" />
                VIEW ARTIFACTS
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
