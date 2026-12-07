/**
 * Page: Dashboard - live readiness of the platform (/ready: database, migrations, Redis, active workers).
 * Data: GET /ready every 5s.
 */
import { api } from '../api/client';
import { usePoll } from '../hooks';

export default function Dashboard() {
  const { data, error } = usePoll(api.ready, 5000);
  return (
    <section>
      <h1>Dashboard</h1>
      {error && <div className="error">{error}</div>}
      {data && (
        <div className="grid">
          <div className="card"><div className="muted">Platform</div><div className="big">{data.ready ? 'Ready' : 'Not ready'}</div></div>
          {Object.entries(data.checks).map(([k, v]) => (
            <div className="card" key={k}><div className="muted">{k}</div><div className="mono">{Array.isArray(v) ? (v.length ? v.join(', ') : 'none') : String(v)}</div></div>
          ))}
        </div>
      )}
    </section>
  );
}
