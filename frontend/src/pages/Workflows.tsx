/**
 * Page: Workflows - the workflow catalog, a definition editor (with the same validation the server applies to the
 * parts the browser can check), launching a run against a project, and the recent runs of that project.
 * Data: GET/POST /api/v1/workflows, POST /api/v1/workflows/:id/runs, GET /api/v1/runs?project_id=…
 * Tests: src/__tests__/workflow.test.ts
 */
import { FormEvent, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api, Project, Workflow, WorkflowDefinition } from '../api/client';
import { StateBadge } from '../components/StateBadge';
import { usePoll } from '../hooks';
import { parseJSON, summarizeRun, validateDefinition } from '../lib/workflow';

const TEMPLATE: WorkflowDefinition = {
  max_parallel: 2,
  steps: [
    { id: 'scan', tool: 'virustotal.yara', with: { rules: '${inputs.rules}', target: '${inputs.target}' } },
    { id: 'record', tool: 'uip.demo.echo', needs: ['scan'], with: { message: '${steps.scan.output.text}' } },
  ],
};

export function RunList({ projectId }: { projectId: string }) {
  const { data, error } = usePoll(() => api.runs(projectId), 3000, [projectId]);
  if (error) return <div className="error">{error}</div>;
  if (!data) return <div className="muted">Loading runs…</div>;
  if (!data.length) return <div className="muted">No runs yet.</div>;
  return (
    <table>
      <thead><tr><th>Run</th><th>State</th><th>Workflow</th><th>Updated</th></tr></thead>
      <tbody>{data.map(r => (
        <tr key={r.id}>
          <td><Link className="mono" to={`/runs/${r.id}`}>{r.id.slice(0, 8)}</Link></td>
          <td><StateBadge state={r.state as never} /></td>
          <td className="mono">{r.workflow_id?.slice(0, 8) ?? '—'}</td>
          <td>{new Date(r.updated_at).toLocaleString()}</td>
        </tr>
      ))}</tbody>
    </table>
  );
}

export function WorkflowLauncher({ workflows, projectId, onStarted }: { workflows: Workflow[]; projectId: string; onStarted: (id: string) => void }) {
  const [selected, setSelected] = useState(workflows[0]?.id ?? '');
  const [inputs, setInputs] = useState('{}');
  const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (!selected && workflows.length) setSelected(workflows[0].id); }, [workflows, selected]);
  async function start(e: FormEvent) {
    e.preventDefault();
    const parsed = parseJSON<Record<string, unknown>>(inputs);
    if (!parsed.ok) return setMsg(parsed.error);
    if (!projectId) return setMsg('pick a project first');
    try {
      const run = await api.startRun(selected, projectId, parsed.value);
      setMsg(null);
      onStarted(run.id);
    } catch (err) { setMsg((err as Error).message); }
  }
  if (!workflows.length) return <div className="muted">No workflow definitions yet — create one below.</div>;
  return (
    <form className="card form" onSubmit={start}>
      <label>Workflow<select value={selected} onChange={e => setSelected(e.target.value)}>
        {workflows.map(w => <option key={w.id} value={w.id}>{w.name} v{w.version} ({w.steps} steps)</option>)}</select></label>
      <label>Inputs (JSON)<textarea className="mono" rows={3} cols={40} value={inputs} onChange={e => setInputs(e.target.value)} /></label>
      <button disabled={!projectId}>Start run</button>
      {msg && <div className="error">{msg}</div>}
    </form>
  );
}

export function DefinitionEditor({ onCreated }: { onCreated: () => void }) {
  const [name, setName] = useState('');
  const [text, setText] = useState(JSON.stringify(TEMPLATE, null, 2));
  const [msg, setMsg] = useState<string | null>(null);
  async function save(e: FormEvent) {
    e.preventDefault();
    const parsed = parseJSON<WorkflowDefinition>(text);
    if (!parsed.ok) return setMsg(parsed.error);
    const invalid = validateDefinition(parsed.value);
    if (invalid) return setMsg(invalid);
    try {
      const wf = await api.createWorkflow(name, parsed.value);
      setMsg(`Created ${wf.name} v${wf.version}`);
      setName('');
      onCreated();
    } catch (err) { setMsg((err as Error).message); }
  }
  return (
    <form className="card" onSubmit={save}>
      <h2>New workflow definition</h2>
      <div className="row">
        <label>Name<input value={name} onChange={e => setName(e.target.value)} required /></label>
      </div>
      <label>Definition (JSON)<textarea className="mono" rows={10} cols={80} value={text} onChange={e => setText(e.target.value)} /></label>
      <button>Save definition</button>
      {msg && <div className={msg.startsWith('Created') ? 'muted' : 'error'}>{msg}</div>}
    </form>
  );
}

export default function Workflows() {
  const navigate = useNavigate();
  const { data: projects } = usePoll(api.projects, 0);
  const { data: workflows, reload } = usePoll(api.workflows, 0);
  const [projectId, setProjectId] = useState('');
  useEffect(() => { if (!projectId && projects?.length) setProjectId(projects[0].id); }, [projects, projectId]);
  const project = projects?.find((p: Project) => p.id === projectId);
  return (
    <section>
      <h1>Workflows</h1>
      <div className="row">
        <label>Project<select value={projectId} onChange={e => setProjectId(e.target.value)}>
          {projects?.map(p => <option key={p.id} value={p.id}>{p.name} ({p.role})</option>)}</select></label>
      </div>
      <h2>Definitions</h2>
      {workflows?.length ? (
        <table>
          <thead><tr><th>Name</th><th>Version</th><th>Steps</th><th>Created</th></tr></thead>
          <tbody>{workflows.map(w => (
            <tr key={w.id}><td>{w.name}</td><td>{w.version}</td><td>{w.steps}</td><td>{new Date(w.created_at).toLocaleString()}</td></tr>
          ))}</tbody>
        </table>
      ) : <div className="muted">No definitions yet.</div>}
      {workflows && project?.role !== 'viewer' && (
        <WorkflowLauncher workflows={workflows} projectId={projectId} onStarted={id => navigate(`/runs/${id}`)} />
      )}
      {project?.role !== 'viewer' && <DefinitionEditor onCreated={reload} />}
      <h2>Recent runs</h2>
      {projectId && <RunList projectId={projectId} />}
    </section>
  );
}
