/**
 * API client: typed fetch wrapper for the backend /api/v1 routes. The session token lives in localStorage and is
 * sent as a Bearer header; a 401 clears it. Errors surface the backend `detail` message.
 * Tests: src/__tests__/app.test.tsx
 */
export type TaskState = 'pending' | 'queued' | 'running' | 'retrying' | 'succeeded' | 'failed' | 'cancelled' | 'timed_out';

export interface Task {
  id: string; project_id: string; tool_id: string; tool_version: string; inputs: Record<string, unknown>;
  state: TaskState; attempt: number; max_attempts: number; timeout_seconds: number; cancel_requested: boolean;
  error_code: string | null; error_message: string | null; result: ResultEnvelope | null;
  created_at: string; queued_at: string | null; started_at: string | null; finished_at: string | null;
}
export interface ResultEnvelope { status: string; artifacts: { type: string; value: unknown }[]; network_isolation: string; provenance_id: string | null; raw_result_id: string | null }
export interface TaskDetail {
  task: Task;
  events: { id: number; type: string; from: string | null; to: string | null; attempt: number; actor: string | null; at: string; payload: Record<string, unknown> }[];
  raw_results: { id: string; attempt: number; exit_code: number | null; stdout: string; stderr: string; stdout_sha256: string; duration_ms: number; network_isolation: string }[];
  provenance: { id: string; attempt: number; tool_id: string; tool_version: string; manifest_sha256: string; inputs_sha256: string; raw_result_id: string; captured_at: string }[];
  entities: { id: string; type: string; value: string }[];
}
export interface ToolInput { name: string; type: 'string' | 'integer' | 'number' | 'boolean' | 'file'; required?: boolean; enum?: string[]; max_bytes?: number; description?: string }
export interface Tool { id: string; name: string; version: string; enabled: boolean; capabilities: string[]; inputs: ToolInput[]; integration: string; trust: string; isolation: string }
export interface Project { id: string; name: string; role: 'owner' | 'analyst' | 'viewer' }

/* Phase 4/5 surface: workflows, runs, capacity and artifacts (see backend/app/core/api_gateway.py). */
export interface WorkflowStep {
  id: string; tool: string; needs?: string[]; when?: string; retries?: number; approval?: boolean;
  on_failure?: 'fail_run' | 'continue' | 'skip_dependents'; foreach?: string; with?: Record<string, unknown>;
}
export interface WorkflowDefinition { max_parallel?: number; steps: WorkflowStep[] }
export interface Workflow { id: string; name: string; version: number; steps: number; created_at: string }
export interface RunStep { state: string; attempt: number; error: string | null; output: Record<string, unknown> | null }
export interface RunTaskLink { id: string; step_id: string | null; tool_id: string; state: TaskState; error_code: string | null; started_at: string | null; finished_at: string | null }
export interface RunEvent { at: number; step: string | null; event: string; attempt?: number; error?: string; reason?: string }
export interface RunSummary { id: string; state: string; workflow_id: string | null; created_at: string; updated_at: string }
export interface RunDetailPayload extends RunSummary {
  steps: Record<string, RunStep>; events: RunEvent[]; inputs: Record<string, unknown>; tasks: RunTaskLink[];
}
export interface ToolRequirements {
  resources: Record<string, number | undefined> | null; system: Record<string, unknown> | null;
  network: { declared_destinations?: string[]; requires_internet?: boolean | null; evidence?: string } | null;
  secrets: string[];
}
export interface ToolDetail {
  id: string; version: string; manifest_sha256: string; requirements: ToolRequirements;
  status: { integration: string; runtime: string; verification: string };
  adapter: string; manifest: {
    name: string; license?: { spdx: string | null };
    source?: { repository_url?: string | null; commit?: string | null };
    inputs?: ToolInput[]; outputs?: { name: string; type: string }[];
  };
}
export interface Capacity {
  host: { cpu_count: number; load_1m: number | null; mem_total_mb: number | null; mem_available_mb: number | null; disk_total_gb: number | null; disk_free_gb: number | null };
  tasks: Record<string, number>;
  queue: { length: number | null; pending: number | null };
  workers: { worker: string; alive: boolean; ttl: number }[];
  limits: { max_queued_per_project: number; max_running_global: number; default_timeout_seconds: number };
  storage: { artifacts: { files: number; bytes: number; root: string } };
  alerts: { level: string; code: string; message: string }[];
}
export interface Metrics extends Capacity {
  today: { by_tool_state: { tool_id: string; state: string; count: number }[]; duration_ms_p50: number | null; duration_ms_p95: number | null };
}
export interface ArtifactRef { id: string; sha256: string; size: number; kind: string; name: string; media_type: string; integrity: string; expires_at: string | null }

export const API_BASE = '/api/v1';
const TOKEN = 'uip.token';
export const getToken = () => localStorage.getItem(TOKEN);
export const setToken = (t: string | null) => (t ? localStorage.setItem(TOKEN, t) : localStorage.removeItem(TOKEN));

export class ApiError extends Error { constructor(public status: number, message: string) { super(message); } }

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { 'content-type': 'application/json' };
  const token = getToken();
  if (token) headers.authorization = `Bearer ${token}`;
  const res = await fetch(path.startsWith('/') && !path.startsWith(API_BASE) && !path.startsWith('/ready') ? API_BASE + path : path, { ...init, headers });
  const body = await res.json().catch(() => ({}));
  if (res.status === 401) setToken(null);
  if (!res.ok) throw new ApiError(res.status, typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail ?? body));
  return body as T;
}

export const api = {
  login: (email: string, password: string) => request<{ token: string }>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  logout: () => request('/auth/logout', { method: 'POST' }),
  me: () => request<{ id: string; email: string; is_admin: boolean }>('/auth/me'),
  ready: () => fetch('/ready').then(r => r.json() as Promise<{ ready: boolean; checks: Record<string, unknown> }>),
  projects: () => request<Project[]>('/projects'),
  createProject: (name: string) => request<Project>('/projects', { method: 'POST', body: JSON.stringify({ name }) }),
  tools: () => request<Tool[]>('/tools'),
  tasks: (projectId: string) => request<Task[]>(`/tasks?project_id=${projectId}`),
  task: (id: string) => request<TaskDetail>(`/tasks/${id}`),
  submit: (projectId: string, toolId: string, inputs: Record<string, unknown>) =>
    request<Task>('/tasks', { method: 'POST', body: JSON.stringify({ project_id: projectId, tool_id: toolId, inputs }) }),
  cancel: (id: string) => request<{ result: string }>(`/tasks/${id}/cancel`, { method: 'POST' }),
  toolDetail: (id: string) => request<ToolDetail>(`/tools/${encodeURIComponent(id)}`),
  taskArtifacts: (id: string) => request<ArtifactRef[]>(`/tasks/${id}/artifacts`),
  workflows: () => request<Workflow[]>('/workflows'),
  createWorkflow: (name: string, definition: WorkflowDefinition) =>
    request<{ id: string; name: string; version: number }>('/workflows', { method: 'POST', body: JSON.stringify({ name, definition }) }),
  runs: (projectId: string) => request<RunSummary[]>(`/runs?project_id=${projectId}`),
  run: (id: string) => request<RunDetailPayload>(`/runs/${id}`),
  startRun: (workflowId: string, projectId: string, inputs: Record<string, unknown>) =>
    request<{ id: string; state: string }>(`/workflows/${workflowId}/runs`, { method: 'POST', body: JSON.stringify({ project_id: projectId, inputs }) }),
  cancelRun: (id: string) => request<{ run_id: string; state: string }>(`/runs/${id}/cancel`, { method: 'POST' }),
  capacity: () => request<Capacity>('/system/capacity'),
  metrics: () => request<Metrics>('/system/metrics'),
};

/** Artifact download: the endpoint needs the bearer header, so the bytes are fetched and saved as a blob. */
export async function downloadArtifact(sha256: string, filename: string): Promise<void> {
  const token = getToken();
  const res = await fetch(`${API_BASE}/artifacts/${sha256}`, { headers: token ? { authorization: `Bearer ${token}` } : {} });
  if (!res.ok) throw new ApiError(res.status, `artifact ${sha256.slice(0, 12)}: HTTP ${res.status}`);
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement('a');
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}
