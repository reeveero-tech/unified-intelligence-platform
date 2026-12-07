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
export interface ToolInput { name: string; type: 'string' | 'integer' | 'number' | 'boolean'; required?: boolean; enum?: string[] }
export interface Tool { id: string; name: string; version: string; enabled: boolean; capabilities: string[]; inputs: ToolInput[]; integration: string; trust: string; isolation: string }
export interface Project { id: string; name: string; role: 'owner' | 'analyst' | 'viewer' }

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
};
