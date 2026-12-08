/**
 * Page: Operations - live capacity and queue health: host CPU/RAM/disk, workers with heartbeat TTL, queue depth
 * and pending count, task counts per state, configured limits, alerts, and today's duration percentiles.
 * Data: GET /api/v1/system/capacity (5s) and GET /api/v1/system/metrics (15s).
 */
import { api } from '../api/client';
import { usePoll } from '../hooks';

const mb = (v: number | null) => (v === null ? '—' : `${v} MB`);
const gb = (v: number | null) => (v === null ? '—' : `${v} GB`);

export default function Operations() {
  const { data, error } = usePoll(api.capacity, 5000);
  const { data: metrics } = usePoll(api.metrics, 15000);
  if (error) return <div className="error">{error}</div>;
  if (!data) return <div className="muted">Loading capacity…</div>;
  const alerts = data.alerts ?? [];
  return (
    <section>
      <h1>Operations</h1>
      {alerts.length ? alerts.map(a => (
        <div className={a.level === 'critical' ? 'error' : 'muted'} key={a.code}>
          <b>{a.level.toUpperCase()}</b> {a.code}: {a.message}
        </div>
      )) : <div className="muted">No alerts.</div>}
      <div className="grid">
        <div className="card"><div className="muted">CPU</div><div className="big">{data.host.cpu_count} cores</div>load {data.host.load_1m ?? '—'}</div>
        <div className="card"><div className="muted">Memory</div><div className="big">{mb(data.host.mem_available_mb)}</div>free of {mb(data.host.mem_total_mb)}</div>
        <div className="card"><div className="muted">Disk</div><div className="big">{gb(data.host.disk_free_gb)}</div>free of {gb(data.host.disk_total_gb)}</div>
        <div className="card"><div className="muted">Queue</div><div className="big">{data.queue.length ?? '—'}</div>{data.queue.pending ?? 0} pending</div>
        <div className="card"><div className="muted">Workers</div><div className="big">{data.workers.filter(w => w.alive).length}</div>of {data.workers.length} alive</div>
        <div className="card"><div className="muted">Artifacts</div><div className="big">{data.storage.artifacts.files}</div>{data.storage.artifacts.bytes} bytes</div>
      </div>

      <h2>Workers</h2>
      {data.workers.length ? (
        <table>
          <thead><tr><th>Worker</th><th>Alive</th><th>Heartbeat TTL</th></tr></thead>
          <tbody>{data.workers.map(w => (
            <tr key={w.worker}><td className="mono">{w.worker}</td><td>{w.alive ? 'yes' : 'no'}</td><td>{w.ttl}s</td></tr>
          ))}</tbody>
        </table>
      ) : <div className="muted">No worker heartbeat — start a tool worker.</div>}

      <h2>Tasks by state</h2>
      <table>
        <thead><tr><th>State</th><th>Count</th></tr></thead>
        <tbody>{Object.entries(data.tasks).map(([k, v]) => <tr key={k}><td>{k}</td><td>{v}</td></tr>)}</tbody>
      </table>

      <h2>Limits</h2>
      <table>
        <thead><tr><th>Limit</th><th>Value</th></tr></thead>
        <tbody>{Object.entries(data.limits).map(([k, v]) => <tr key={k}><td>{k}</td><td>{String(v)}</td></tr>)}</tbody>
      </table>

      {metrics && (
        <>
          <h2>Today</h2>
          <div className="grid">
            <div className="card"><div className="muted">Duration p50</div><div className="big">{metrics.today.duration_ms_p50 ?? '—'} ms</div></div>
            <div className="card"><div className="muted">Duration p95</div><div className="big">{metrics.today.duration_ms_p95 ?? '—'} ms</div></div>
          </div>
          <table>
            <thead><tr><th>Tool</th><th>State</th><th>Count</th></tr></thead>
            <tbody>{metrics.today.by_tool_state.map(r => <tr key={`${r.tool_id}-${r.state}`}><td>{r.tool_id}</td><td>{r.state}</td><td>{r.count}</td></tr>)}</tbody>
          </table>
        </>
      )}
    </section>
  );
}
