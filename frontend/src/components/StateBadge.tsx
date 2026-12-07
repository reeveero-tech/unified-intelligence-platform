/**
 * StateBadge: colored pill for a task state. Tests: src/__tests__/app.test.tsx
 */
import type { TaskState } from '../api/client';

export function StateBadge({ state }: { state: TaskState }) {
  return <span className={`badge badge-${state}`}>{state.replace('_', ' ')}</span>;
}
