/**
 * Page: ToolCenter - registered tools from the Tool Registry (/api/v1/tools): version, trust, isolation, capabilities.
 * Install/enable/configure actions arrive with the installation manager (phase 4).
 */
import { api } from '../api/client';
import { usePoll } from '../hooks';

export default function ToolCenter() {
  const { data, error } = usePoll(api.tools, 0);
  return (
    <section>
      <h1>Tool Center</h1>
      {error && <div className="error">{error}</div>}
      <table>
        <thead><tr><th>Tool</th><th>Version</th><th>Integration</th><th>Trust</th><th>Isolation</th><th>Capabilities</th></tr></thead>
        <tbody>{data?.map(t => (
          <tr key={t.id}><td><b>{t.name}</b><div className="mono muted">{t.id}</div></td><td>{t.version}</td><td>{t.integration}</td>
            <td>{t.trust}</td><td>{t.isolation}</td><td>{t.capabilities.join(', ')}</td></tr>
        ))}</tbody>
      </table>
    </section>
  );
}
