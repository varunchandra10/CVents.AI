export type ViewMode = "EXTERIOR" | "INTERIOR";

export type ClimateMode = "AUTO" | "DAWN" | "DAY" | "DUSK" | "NIGHT" | "RAIN";

export type DeliveryState =
  | "IDLE"
  | "PICKUP"
  | "WALK_TO_BOX"
  | "DEPOSIT"
  | "WAITING_AT_BOX"
  | "WALK_TO_OUTBOX"
  | "PICKUP_FROM_OUTBOX"
  | "WALK_TO_SHELF"
  | "DEPOSIT_ON_SHELF"
  | "WALK_TO_DESK"
  | "SIT_DOWN";

export type ReactStage =
  | "IDLE"
  | "PARSER"
  | "RETRIEVER"
  | "ARCHITECT_DRAFT1"
  | "AUDIT_PASS1"
  | "RECIRCULATE_ELEVATOR"
  | "RETURN_TO_ARCHITECT"
  | "ARCHITECT_DRAFT2"
  | "AUDIT_PASS2"
  | "HITL_WAIT"
  | "HITL_RESOLVED"
  | "FINAL_APPROVAL"
  | "DISPATCHED_TO_OUTBOX";

export type HitlChoice = "CONFIRM_ADD" | "TRANSFERABLE" | "SKIP_HONEST";

export interface JobDescription {
  role: string;
  company: string;
  skills: string[];
  seniority: string;
  fileSource: string;
}

export interface SystemNetwork {
  online: boolean;
  type: string;
  downlink: number;
  rtt: number;
  ping: number;
  pingTesting: boolean;
}

export interface NeuralServerState {
  connected: boolean;
  baseUrl: string;
  activeModel: string;
  tps: number;
  latencyMs: number;
  availableModels: string[];
  testing: boolean;
  testStatus: string;
}

export interface PowerTelemetry {
  charging: boolean;
  batteryLevel: number;
  acConnected: boolean;
  cpuCores: number;
  memoryGb: number;
  batteryHealth: string;
}

export interface LiveWeatherData {
  areaName: string;
  temperatureC: number;
  weatherCode: number;
  isDay: boolean;
  simHour: number;
  timeString: string;
  latitude: number;
  longitude: number;
  error?: string;
}

export interface FactoryLayout {
  fw: number;
  fh: number;
  sideDepth: number;
  fx: number;
  fy: number;
  rackW: number;
  rackH: number;
  rackX: number;
  deskW: number;
  deskH: number;
  deskX: number;
  deskSeatX: number;
  inBoxWaitX: number;
  outBoxPickX: number;
  shelfTargetX: number;
}

export interface CuteBotConfig {
  bodyColor: string;
  bodyDark: string;
  bellyColor: string;
  accentColor: string;
  eyeColor: string;
  seed: number;
}

export interface InteractiveBounds {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface BadgeOptions {
  padX?: number;
  padY?: number;
  fontSize?: number;
  font?: string;
  bg?: string;
  border?: string;
  borderWidth?: number;
  dotColor?: string;
  dotGlow?: string;
  dotRadius?: number;
  color?: string;
  radius?: number;
}

export interface AtmosphericWeights {
  dawn: number;
  day: number;
  dusk: number;
  night: number;
}
