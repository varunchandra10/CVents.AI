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

export async function createApiClient(baseUrl = "http://127.0.0.1:8000"): Promise<AxiosInstance> {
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
