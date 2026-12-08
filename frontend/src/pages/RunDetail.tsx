/**
 * Page: RunDetail (/runs/:id) - one workflow run end to end: state, per-step states and errors, the event timeline,
 * the tasks each step produced (linked to their full trace) and cancel while the run is active.
 * Data: GET /api/v1/runs/:id every 1.5s, POST /api/v1/runs/:id/cancel.
 */
import { Link, useParams } from 'react-router-dom';
import { api } from '../api/client';
import { StateBadge } from '../components/StateBadge';
import { usePoll } from '../hooks';
import { eventLine, summarizeRun } from '../lib/workflow';

const ACTIVE = ['pending', 'running', 'awaiting_approval', 'paused'];

export default function RunDetail() {
  const { id = '' } = useParams();
  const { data, error, reload } = usePoll(() => api.run(id), 1500, [id]);
  if (error) return <div className="error">{error}</div>;
  if (!data) return <div className="muted">Loading run…</div>;
  const summary = summarizeRun(data);
  const stepIds = Object.keys(data.steps ?? {});
  return (
    <section>
      <h1>Run <span className="mono">{data.id.slice(0, 8)}</span> <StateBadge state={data.state as never} /></h1>
      <div className="grid">
        <div className="card"><div className="muted">Progress</div><div className="big">{summary.text}</div></div>
        <div className="card"><div className="muted">Workflow</div><span className="mono">{data.workflow_id?.slice(0, 8) ?? '—'}</span></div>
        <div className="card"><div className="muted">Created → updated</div>{new Date(data.created_at).toLocaleString()}<br />{new Date(data.updated_at).toLocaleString()}</div>
        <div className="card"><div className="muted">Tasks</div>{data.tasks?.length ?? 0}</div>
      </div>
      {ACTIVE.includes(data.state) && <button onClick={() => api.cancelRun(data.id).then(reload)}>Cancel run</button>}

      <h2>Steps</h2>
      <table>
        <thead><tr><th>Step</th><th>State</th><th>Attempt</th><th>Error</th><th>Output</th><th>Task</th></tr></thead>
        <tbody>{stepIds.map(sid => {
          const s = data.steps[sid];
          const task = data.tasks?.find(t => t.step_id === sid);
          return (
            <tr key={sid}>
              <td className="mono">{sid}</td>
              <td><StateBadge state={s.state as never} /></td>
              <td>{s.attempt}</td>
              <td className="error">{s.error ?? ''}</td>
              <td className="mono">{s.output?.text ? String(s.output.text).slice(0, 80) : s.output ? 'json' : '—'}</td>
              <td>{task ? <Link className="mono" to={`/tasks/${task.id}`}>{task.id.slice(0, 8)}</Link> : '—'}</td>
            </tr>
          );
        })}</tbody>
      </table>

      {stepIds.length === 0 && <div className="muted">No steps recorded yet.</div>}

      <h2>Inputs</h2>
      <pre>{JSON.stringify(data.inputs ?? {}, null, 2)}</pre>

      <h2>Trace</h2>
      <pre>{data.events?.length ? data.events.map(eventLine).join('\n') : 'no events yet'}</pre>
    </section>
  );
}
