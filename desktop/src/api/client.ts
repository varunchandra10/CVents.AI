/**
 * client.ts — CVents.AI
 * API client configured with Tauri session token authentication.
 * Enforces local loopback requests (127.0.0.1).
 */

import axios, { AxiosInstance } from "axios";

export interface DatabaseHealth {
  status: string;
  is_healthy: boolean;
  journal_mode: string;
  foreign_keys_enabled: boolean;
  tables_present_count: number;
  missing_tables: string[];
}

export interface OllamaHealth {
  status: string;
  is_healthy: boolean;
  base_url: string;
  models_available: string[];
  missing_models: string[];
  error_message?: string;
}

export interface DiskHealth {
  status: string;
  is_healthy: boolean;
  path: string;
  total_gb: number;
  free_gb: number;
  free_percent: number;
}

export interface StackHealthResponse {
  status: "OK" | "DEGRADED" | "UNHEALTHY";
  timestamp: string;
  database: DatabaseHealth;
  ollama: OllamaHealth;
  disk: DiskHealth;
}

export const API_HOST = "127.0.0.1:8000";
export const API_BASE_URL = `http://${API_HOST}`;
export const WS_BASE_URL = `ws://${API_HOST}`;

let cachedSessionToken: string | null = null;

export async function getSessionToken(): Promise<string> {
  if (cachedSessionToken) {
    return cachedSessionToken;
  }

  // Attempt to invoke Tauri IPC command
  try {
    const { invoke } = await import("@tauri-apps/api/core");
    cachedSessionToken = await invoke<string>("get_session_token");
    return cachedSessionToken;
  } catch {
    // Development fallback outside of Tauri webview
    return "";
  }
}

export async function createApiClient(baseUrl = API_BASE_URL): Promise<AxiosInstance> {
  const token = await getSessionToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (token) {
    headers["X-Session-Token"] = token;
  }

  return axios.create({
    baseURL: baseUrl,
    headers,
    timeout: 10000,
  });
}

export async function fetchHealth(): Promise<StackHealthResponse> {
  const client = await createApiClient();
  const response = await client.get<StackHealthResponse>("/health");
  return response.data;
}

export async function downloadResumePdf(resume: unknown): Promise<Blob> {
  const client = await createApiClient();
  const response = await client.post("/generation/export/pdf", resume, {
    responseType: "blob",
  });
  return response.data;
}

export async function downloadResumeDocx(resume: unknown): Promise<Blob> {
  const client = await createApiClient();
  const response = await client.post("/generation/export/docx", resume, {
    responseType: "blob",
  });
  return response.data;
}

export async function downloadCoverLetterPdf(coverLetter: unknown): Promise<Blob> {
  const client = await createApiClient();
  const response = await client.post("/generation/cover-letter/export/pdf", coverLetter, {
    responseType: "blob",
  });
  return response.data;
}

export async function downloadCoverLetterDocx(coverLetter: unknown): Promise<Blob> {
  const client = await createApiClient();
  const response = await client.post("/generation/cover-letter/export/docx", coverLetter, {
    responseType: "blob",
  });
  return response.data;
}

export function saveBlobToFile(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// =============================================================================
// Agent Factory Pipeline Integration APIs
// =============================================================================

export interface VaultSyncResult {
  total_projects: number;
  total_evidence_nodes: number;
  new_projects: number;
  updated_projects: number;
  unchanged_projects: number;
  synced_at: string;
}

export interface JobDescriptionResponse {
  id: string;
  company_name: string;
  role_title: string;
  mandatory_requirements: Array<{ id: string; raw_text: string }>;
  preferred_requirements: Array<{ id: string; raw_text: string }>;
  extracted_ats_keywords: string[];
}

export interface MatchResultResponse {
  id: string;
  job_id: string;
  match_score: number;
  direct_matches: number;
  partial_matches: number;
  gap_count: number;
  overall_tier: string;
}

export interface GeneratedResumeResponse {
  id: string;
  job_id: string;
  candidate_name: string;
  candidate_email: string;
  professional_summary: string;
  sections: Array<{
    title?: string;
    section_name?: string;
    bullets: Array<{ text: string; primary_evidence_id?: string }>;
  }>;
  bullet_count: number;
  targeted_keywords: string[];
  template: string;
  resume_payload: unknown;
}

export interface ATSLintResponse {
  ats_score: number;
  passed: boolean;
  anti_ai_passed: boolean;
  banned_tropes_found: number;
  nli_groundedness_score: number;
  extractability_passed: boolean;
  checks_passed: number;
  total_checks: number;
  file_size_bytes: number;
  diagnostics: string[];
}

export interface ParsedProjectItem {
  id: string;
  title: string;
  role?: string | null;
  date_range?: string | null;
  category: string;
  technologies: string[];
  overview?: string | null;
  architecture?: string | null;
  source_file: string;
  source_doc_id: string;
  evidence_ids: string[];
  bullets?: Array<{ text: string }>;
}

export async function syncVault(
  projectsDir?: string,
  aboutMePath?: string
): Promise<VaultSyncResult> {
  const client = await createApiClient();
  const payload: Record<string, string> = {};
  if (projectsDir) payload.projects_dir = projectsDir;
  if (aboutMePath) payload.about_me_path = aboutMePath;
  const response = await client.post<VaultSyncResult>("/vault/sync", payload);
  return response.data;
}

export async function reloadVault(
  projectsDir?: string,
  aboutMePath?: string
): Promise<VaultSyncResult> {
  const client = await createApiClient();
  const payload: Record<string, string> = {};
  if (projectsDir) payload.projects_dir = projectsDir;
  if (aboutMePath) payload.about_me_path = aboutMePath;
  const response = await client.post<VaultSyncResult>("/vault/reload", payload);
  return response.data;
}

export async function fetchVaultProjects(): Promise<ParsedProjectItem[]> {
  const client = await createApiClient();
  const response = await client.get<ParsedProjectItem[]>("/vault/projects");
  return response.data;
}

export async function fetchVaultStatus(): Promise<{
  projects_dir?: string;
  about_me_path?: string;
  total_projects: number;
  total_evidence_nodes: number;
  last_synced_at?: string;
}> {
  const client = await createApiClient();
  const response = await client.get("/vault/status");
  return response.data;
}

export async function analyzeJob(
  rawText: string,
  companyName?: string,
  roleTitle?: string
): Promise<JobDescriptionResponse> {
  const client = await createApiClient();
  const response = await client.post<JobDescriptionResponse>("/jobs/analyze", {
    raw_text: rawText,
    company_name: companyName,
    role_title: roleTitle,
  });
  return response.data;
}

export async function matchJob(jobId: string): Promise<MatchResultResponse> {
  const client = await createApiClient();
  const response = await client.post<MatchResultResponse>(`/jobs/${jobId}/match`);
  return response.data;
}

export async function generateResume(payload: {
  job_id?: string;
  match_result_id?: string;
  role_title?: string;
  company_name?: string;
  target_skills?: string[];
}): Promise<GeneratedResumeResponse> {
  const client = await createApiClient();
  const response = await client.post<GeneratedResumeResponse>("/generation/generate-resume", payload);
  return response.data;
}

export async function lintATS(payload: {
  resume?: unknown;
  job_id?: string;
  target_keywords?: string[];
}): Promise<ATSLintResponse> {
  const client = await createApiClient();
  const response = await client.post<ATSLintResponse>("/generation/lint-ats", payload);
  return response.data;
}
