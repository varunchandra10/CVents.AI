export type WorkstationId =
  | "vault_reader"
  | "jd_analyzer"
  | "matcher_curator"
  | "resume_forge"
  | "quality_inspector";

export type WorkstationStatus = "idle" | "running" | "completed" | "error";

export type MascotState = "idle" | "collecting" | "walking" | "working" | "celebrating";

export interface WorkstationData {
  id: WorkstationId;
  name: string;
  subAgentTitle: string;
  description: string;
  status: WorkstationStatus;
  progress: number; // 0 to 100
  metricLabel?: string;
  metricValue?: string;
  logs: string[];
}

export interface WorkflowTelemetryEvent {
  event: string;
  stage?: WorkstationId;
  status?: string;
  progress?: number;
  message?: string;
  details?: Record<string, unknown>;
  timestamp?: string;
}
