/**
 * Page: ToolCenter - registered tools from the Tool Registry (/api/v1/tools), and for the selected tool its contract:
 * inputs, resource limits, system/network requirements, secrets, adapter, licence and verification status
 * (/api/v1/tools/:id). Requirement data comes from the same manifest the worker executes.
 * Tests: src/__tests__/workflow.test.ts (detail rendering with a stubbed fetch)
 */
import { useState } from 'react';
import { api, ToolDetail } from '../api/client';
import { usePoll } from '../hooks';

export function ToolRequirements({ detail }: { detail: ToolDetail }) {
  const r = detail.requirements;
  const res = r.resources ?? {};
  return (
    <div className="card">
      <h2>{detail.manifest.name} <span className="mono muted">{detail.id} v{detail.version}</span></h2>
      <div className="grid">
        <div className="card"><div className="muted">Adapter / status</div>{detail.adapter}<br />
          {detail.status.integration} · {detail.status.runtime} · {detail.status.verification}</div>
        <div className="card"><div className="muted">License</div>{detail.manifest.license?.spdx ?? '—'}</div>
        <div className="card"><div className="muted">Pinned commit</div><span className="mono">{detail.manifest.source?.commit?.slice(0, 12) ?? '—'}</span></div>
        <div className="card"><div className="muted">Network</div>
          {r.network?.requires_internet ? 'egress declared' : 'no egress'}{r.network?.declared_destinations?.length ? `: ${r.network.declared_destinations.join(', ')}` : ''}</div>
        <div className="card"><div className="muted">Secrets</div>{r.secrets.length ? r.secrets.join(', ') : 'none'}</div>
        <div className="card"><div className="muted">Resources</div>
          {res.cpu_seconds ?? '—'} s CPU · {res.memory_mb ?? '—'} MB · {res.timeout_seconds ?? '—'} s timeout
          {res.max_parallel ? ` · max ${res.max_parallel} parallel` : ''}</div>
      </div>
      <h2>Inputs</h2>
      <table>
        <thead><tr><th>Name</th><th>Type</th><th>Required</th><th>Notes</th></tr></thead>
        <tbody>{(detail.manifest.inputs ?? []).map(i => (
          <tr key={i.name}><td className="mono">{i.name}</td><td>{i.type}</td><td>{i.required ? 'yes' : 'no'}</td>
            <td className="muted">{i.enum ? `one of ${i.enum.join(', ')}` : i.max_bytes ? `≤ ${i.max_bytes} bytes` : ''}</td></tr>
        ))}</tbody>
      </table>
      <div className="muted">Manifest sha256 <span className="mono">{detail.manifest_sha256.slice(0, 16)}</span></div>
    </div>
  );
}

export default function ToolCenter() {
  const { data, error } = usePoll(api.tools, 0);
  const [selected, setSelected] = useState<string | null>(null);
  const { data: detail } = usePoll(() => (selected ? api.toolDetail(selected) : Promise.resolve(null)), 0, [selected]);
  return (
    <section>
      <h1>Tool Center</h1>
      {error && <div className="error">{error}</div>}
      <table>
        <thead><tr><th>Tool</th><th>Version</th><th>Integration</th><th>Trust</th><th>Isolation</th><th>Capabilities</th></tr></thead>
        <tbody>{data?.map(t => (
          <tr key={t.id} className="clickable" onClick={() => setSelected(t.id)}>
            <td><b>{t.name}</b><div className="mono muted">{t.id}</div></td><td>{t.version}</td><td>{t.integration}</td>
            <td>{t.trust}</td><td>{t.isolation}</td><td>{t.capabilities.join(', ')}</td></tr>
        ))}</tbody>
      </table>
      {selected && !detail && <div className="muted">Loading requirements…</div>}
      {detail && <ToolRequirements detail={detail} />}
      {!selected && data?.length ? <div className="muted">Select a tool to see its inputs, limits and requirements.</div> : null}
    </section>
  );
}
