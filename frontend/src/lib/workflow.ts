/**
 * Pure helpers for the workflow screens: JSON parsing with a readable error, step summaries and run progress.
 * Kept free of React so they are unit-testable without a DOM.
 * Tests: src/__tests__/workflow.test.ts
 */
import type { RunDetailPayload, WorkflowDefinition, WorkflowStep } from '../api/client';

export type Parsed<T> = { ok: true; value: T } | { ok: false; error: string };

/** Parse the definition/inputs textarea: a JSON object, or a readable error the form shows under the field. */
export function parseJSON<T = Record<string, unknown>>(text: string): Parsed<T> {
  const trimmed = text.trim();
  if (!trimmed) return { ok: true, value: {} as T };
  try {
    const value = JSON.parse(trimmed) as T;
    if (value === null || typeof value !== 'object' || Array.isArray(value)) {
      return { ok: false, error: 'must be a JSON object' };
    }
    return { ok: true, value };
  } catch (e) {
    return { ok: false, error: `invalid JSON: ${(e as Error).message}` };
  }
}

/** Validate the parts of a definition the UI can check before the server does. */
export function validateDefinition(def: WorkflowDefinition): string | null {
  if (!Array.isArray(def.steps) || def.steps.length === 0) return 'definition needs at least one step';
  const ids = new Set<string>();
  for (const s of def.steps) {
    if (!s.id || !s.tool) return 'every step needs an id and a tool';
    if (ids.has(s.id)) return `duplicate step id ${s.id}`;
    ids.add(s.id);
  }
  for (const s of def.steps) {
    for (const n of s.needs ?? []) if (!ids.has(n)) return `step ${s.id} needs unknown step ${n}`;
  }
  return null;
}

export function stepLabel(s: WorkflowStep): string {
  const deps = s.needs?.length ? ` ← ${s.needs.join(', ')}` : '';
  return `${s.id} · ${s.tool}${deps}`;
}

/** "3/3 steps succeeded, run failed" style summary for the list and detail header. */
export function summarizeRun(run: RunDetailPayload): { total: number; done: number; failed: number; text: string } {
  const states = Object.values(run.steps ?? {}).map(s => s.state);
  const done = states.filter(s => s === 'succeeded').length;
  const failed = states.filter(s => s === 'failed').length;
  const pending = states.filter(s => s === 'pending' || s === 'running' || s === 'awaiting_approval').length;
  const text = `${done}/${states.length} succeeded${failed ? `, ${failed} failed` : ''}${pending ? `, ${pending} active` : ''}`;
  return { total: states.length, done, failed, text };
}

/** Ordered events for the timeline: the API stores them in append order already, newest last. */
export function eventLine(e: { at: number; step: string | null; event: string }): string {
  const ts = new Date(e.at * 1000).toLocaleTimeString();
  return `${ts}  ${e.step ? `${e.step}: ` : ''}${e.event}`;
}
