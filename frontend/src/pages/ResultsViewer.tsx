/**
 * Page: ResultsViewer (/tasks/:id) - full trace of one task: state, timings, attempts, error, ResultEnvelope
 * artifacts, raw stdout/stderr per attempt, provenance, linked entities and the event log; cancel while active.
 */
import { useParams } from 'react-router-dom';
import { api, ArtifactRef, downloadArtifact } from '../api/client';
import { StateBadge } from '../components/StateBadge';
import { usePoll } from '../hooks';

const ACTIVE = ['pending', 'queued', 'running', 'retrying'];

export default function ResultsViewer() {
  const { id = '' } = useParams();
  const { data, error, reload } = usePoll(() => api.task(id), 1500, [id]);
  const { data: artifacts } = usePoll(() => (id ? api.taskArtifacts(id) : Promise.resolve([] as ArtifactRef[])), 5000, [id]);
  if (error) return <div className="error">{error}</div>;
  if (!data) return <div className="muted">Loading…</div>;
  const t = data.task;
  return (
    <section>
      <h1>Task <span className="mono">{t.id.slice(0, 8)}</span> <StateBadge state={t.state} /></h1>
      {ACTIVE.includes(t.state) && <button onClick={() => api.cancel(t.id).then(reload)}>Cancel task</button>}
      <div className="grid">
        <div className="card"><div className="muted">Tool</div>{t.tool_id} v{t.tool_version}</div>
        <div className="card"><div className="muted">Attempt</div>{t.attempt}/{t.max_attempts}</div>
        <div className="card"><div className="muted">Started → finished</div>{t.started_at ?? '—'}<br />{t.finished_at ?? '—'}</div>
        <div className="card"><div className="muted">Network isolation</div>{t.result?.network_isolation ?? '—'}</div>
      </div>
      {t.error_code && <div className="error"><b>{t.error_code}</b>: {t.error_message}</div>}
      <h2>Inputs</h2><pre>{JSON.stringify(t.inputs, null, 2)}</pre>
      <h2>Artifacts</h2><pre>{JSON.stringify(t.result?.artifacts ?? [], null, 2)}</pre>
      {artifacts?.length ? (
        <table>
          <thead><tr><th>Kind</th><th>Name</th><th>Size</th><th>sha256</th><th>Integrity</th><th></th></tr></thead>
          <tbody>{artifacts.map(a => (
            <tr key={a.id}><td>{a.kind}</td><td className="mono">{a.name}</td><td>{a.size} B</td>
              <td className="mono">{a.sha256.slice(0, 12)}</td><td>{a.integrity}</td>
              <td><button className="link" onClick={() => downloadArtifact(a.sha256, a.name).catch(e => alert(String(e)))}>Download</button></td></tr>
          ))}</tbody>
        </table>
      ) : <div className="muted">No stored artifacts for this task.</div>}
      <h2>Entities</h2>
      {data.entities.length ? <ul>{data.entities.map(e => <li key={e.id}><b>{e.type}</b> {e.value}</li>)}</ul> : <div className="muted">None</div>}
      <h2>Raw output</h2>
      {data.raw_results.map(r => (
        <div className="card" key={r.id}>
          <div className="muted">Attempt {r.attempt} · exit {String(r.exit_code)} · {r.duration_ms} ms · sha256 {r.stdout_sha256.slice(0, 12)}</div>
          <pre>{r.stdout || '(empty stdout)'}</pre>{r.stderr && <pre className="stderr">{r.stderr}</pre>}
        </div>
      ))}
      <h2>Provenance</h2>
      <table><thead><tr><th>Attempt</th><th>Tool</th><th>Manifest sha256</th><th>Inputs sha256</th><th>Captured</th></tr></thead>
        <tbody>{data.provenance.map(p => <tr key={p.id}><td>{p.attempt}</td><td>{p.tool_id} {p.tool_version}</td>
          <td className="mono">{p.manifest_sha256.slice(0, 16)}</td><td className="mono">{p.inputs_sha256.slice(0, 16)}</td><td>{p.captured_at}</td></tr>)}</tbody></table>
      <h2>Events</h2>
      <table><thead><tr><th>#</th><th>Event</th><th>Transition</th><th>Attempt</th><th>Actor</th><th>At</th></tr></thead>
        <tbody>{data.events.map(e => <tr key={e.id}><td>{e.id}</td><td>{e.type}</td><td>{e.from ?? ''} {e.to ? `→ ${e.to}` : ''}</td>
          <td>{e.attempt}</td><td className="mono">{e.actor}</td><td>{e.at}</td></tr>)}</tbody></table>
    </section>
  );
}
