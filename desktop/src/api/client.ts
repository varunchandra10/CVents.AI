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

export const API_HOST = "127.0.0.1:8001";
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
    timeout: 60000,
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

export interface GenerateResumeParams {
  job_id?: string;
  match_result_id?: string;
  role_title?: string;
  company_name?: string;
  target_skills?: string[];
  template?: string;
  jd_text?: string;
  projects_dir?: string;
  about_me_path?: string;
  generate_cover_letter?: boolean;
  output_dir?: string;
  target_pages?: number;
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
    bullets?: Array<{
      id?: string;
      text: string;
      primary_evidence_id?: string;
      claim_type?: string;
      contains_metric?: boolean;
      metric_value?: any;
    }>;
    entries?: Array<any>;
    free_text?: string;
  }>;
  bullet_count: number;
  targeted_keywords: string[];
  template: string;
  resume_payload: any;
  pdf_path?: string | null;
  docx_path?: string | null;
  markdown_path?: string | null;
  cover_letter_pdf_path?: string | null;
  cover_letter_docx_path?: string | null;
  cover_letter_markdown_path?: string | null;
  cover_letter_payload?: any | null;
  ats_gap_report?: {
    ats_match_percentage: number;
    is_passing: boolean;
    matched_skills: string[];
    missing_must_have: string[];
    missing_nice_to_have: string[];
    synonym_opportunities?: Array<any>;
    actionable_recommendations?: string[];
  } | null;
  tailoring_report_path?: string | null;
  layout_report?: any | null;
  page_count?: number | null;
  fits_target_pages?: boolean | null;
  verification_report?: {
    passed: boolean;
    blockers: string[];
    warnings: string[];
    total_checks: number;
    passed_checks: number;
    metrics_verified: number;
    metrics_flagged: number;
    hyperlinks_checked: number;
    hyperlinks_failed: number;
    provenance_bullets_checked?: number;
    provenance_bullets_failed?: number;
  } | null;
  delivery_status?: string | null;
  delivery_report_path?: string | null;
  generated_files: string[];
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

export async function generateResume(
  payload: GenerateResumeParams
): Promise<GeneratedResumeResponse> {
  const client = await createApiClient();
  const response = await client.post<GeneratedResumeResponse>(
    "/generation/generate-resume",
    payload,
    { timeout: 120000 }
  );
  return response.data;
}

export async function downloadArtifact(
  filePathOrName: string,
  downloadName?: string
): Promise<Blob> {
  const client = await createApiClient();
  const response = await client.get("/generation/download-artifact", {
    params: { path: filePathOrName },
    responseType: "blob",
    timeout: 30000,
  });
  if (downloadName) {
    saveBlobToFile(response.data, downloadName);
  }
  return response.data;
}

export async function fetchLatestResume(): Promise<GeneratedResumeResponse | null> {
  const client = await createApiClient();
  try {
    const response = await client.get<GeneratedResumeResponse>("/generation/latest-resume");
    return response.data;
  } catch {
    return null;
  }
}

export async function fetchShowcaseData(): Promise<any> {
  const client = await createApiClient();
  const response = await client.get("/generation/showcase-data");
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

// ==============================================================================
// 4-Agent Factory API (/api/factory)
// ==============================================================================

export type FactoryState =
  | "INGESTING"
  | "AWAITING_JD_CLARIFICATION"
  | "RETRIEVING"
  | "BUILDING_DOCX"
  | "SCORING_ATS"
  | "AWAITING_ATS_FEEDBACK"
  | "COMPLETED"
  | "FAILED";

export interface FactoryClarificationQuestion {
  id: string;
  agent: string;
  field: string;
  prompt: string;
  required: boolean;
  suggested_default?: string | null;
  options: string[];
  context?: string | null;
}

export interface FactoryAtsReviewResult {
  ats_score: number;
  passed_threshold: boolean;
  matched_skills: string[];
  missing_must_have: string[];
  missing_nice_to_have: string[];
  missing_ats_phrases: string[];
  personalized_questions: FactoryClarificationQuestion[];
  report_markdown: string;
}

export interface FactorySessionResponse {
  session_id: string;
  state: FactoryState;
  ingested_jd?: {
    role_title: string;
    company_name: string;
    seniority: string;
    engineering_domain: string;
    must_have_skills: string[];
    nice_to_have_skills: string[];
    ats_keyword_phrases: string[];
    clarified: boolean;
    warnings: string[];
  } | null;
  clarification_questions: FactoryClarificationQuestion[];
  ats_score?: number | null;
  passed_threshold?: boolean | null;
  ats_review?: FactoryAtsReviewResult | null;
  docx_path?: string | null;
  pdf_path?: string | null;
  markdown_path?: string | null;
  loop_count: number;
  max_loops: number;
  warnings: string[];
  message: string;
}

export async function factoryIngest(
  jdText: string,
  sourceFilename?: string,
  includeCoverLetter = false
): Promise<FactorySessionResponse> {
  const client = await createApiClient();
  const response = await client.post<FactorySessionResponse>(
    "/api/factory/ingest",
    {
      jd_text: jdText,
      source_filename: sourceFilename,
      include_cover_letter: includeCoverLetter,
    },
    { timeout: 120000 }
  );
  return response.data;
}

export async function factoryClarify(
  sessionId: string,
  answers: Record<string, unknown>
): Promise<FactorySessionResponse> {
  const client = await createApiClient();
  const response = await client.post<FactorySessionResponse>(
    `/api/factory/${sessionId}/clarify`,
    { answers },
    { timeout: 120000 }
  );
  return response.data;
}

export async function factoryAtsFeedback(
  sessionId: string,
  payload: {
    approved_skills?: string[];
    notes?: Record<string, string>;
    pass_as_is?: boolean;
  }
): Promise<FactorySessionResponse> {
  const client = await createApiClient();
  const response = await client.post<FactorySessionResponse>(
    `/api/factory/${sessionId}/ats-feedback`,
    payload,
    { timeout: 120000 }
  );
  return response.data;
}

export async function factoryGetSession(
  sessionId: string
): Promise<FactorySessionResponse> {
  const client = await createApiClient();
  const response = await client.get<FactorySessionResponse>(
    `/api/factory/${sessionId}`,
    { timeout: 30000 }
  );
  return response.data;
}
