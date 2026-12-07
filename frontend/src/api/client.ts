/**
 * API client: typed fetch wrapper for /api/v1 with ApiEnvelope unwrapping and auth session cookie.
 * Develop: generated types from backend OpenAPI (openapi-typescript) in phase 2.
 * Tests: error envelope handling.
 */
export interface ApiEnvelope<T> { data: T | null; error: { code: string; message: string } | null; requestId: string }
export const API_BASE = "/api/v1";
