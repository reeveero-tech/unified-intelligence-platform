/**
 * Page: TaskMonitor - choose/create a project, submit a task for a registered tool (form generated from the
 * manifest inputs), and watch task states refresh every 1.5s. Rows open the ResultsViewer.
 * Tests: src/__tests__/app.test.tsx
 */
import { FormEvent, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, Project, Tool } from '../api/client';
import { StateBadge } from '../components/StateBadge';
import { usePoll } from '../hooks';

export function TaskList({ projectId }: { projectId: string }) {
  const { data, error } = usePoll(() => api.tasks(projectId), 1500, [projectId]);
  if (error) return <div className="error">{error}</div>;
  if (!data) return <div className="muted">Loading tasks…</div>;
  if (!data.length) return <div className="muted">No tasks yet.</div>;
  return (
    <table>
      <thead><tr><th>Task</th><th>Tool</th><th>State</th><th>Attempt</th><th>Created</th><th>Error</th></tr></thead>
      <tbody>{data.map(t => (
        <tr key={t.id}>
          <td><Link to={`/tasks/${t.id}`} className="mono">{t.id.slice(0, 8)}</Link></td>
          <td>{t.tool_id}</td><td><StateBadge state={t.state} /></td><td>{t.attempt}/{t.max_attempts}</td>
          <td>{new Date(t.created_at).toLocaleString()}</td><td className="muted">{t.error_code ?? ''}</td>
        </tr>
      ))}</tbody>
    </table>
  );
}

function SubmitForm({ projectId, tools }: { projectId: string; tools: Tool[] }) {
  const [toolId, setToolId] = useState(tools[0]?.id ?? '');
  const [values, setValues] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<string | null>(null);
  const tool = tools.find(t => t.id === toolId);
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!tool) return;
    const inputs: Record<string, unknown> = {};
    for (const i of tool.inputs) {
      const v = values[i.name];
      if (v === undefined || v === '') continue;
      inputs[i.name] = i.type === 'number' || i.type === 'integer' ? Number(v) : i.type === 'boolean' ? v === 'true' : v;
    }
    try { const t = await api.submit(projectId, tool.id, inputs); setMsg(`Submitted ${t.id.slice(0, 8)}`); setValues({}); }
    catch (err) { setMsg((err as Error).message); }
  }
  return (
    <form className="card form" onSubmit={submit}>
      <label>Tool<select value={toolId} onChange={e => setToolId(e.target.value)}>{tools.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
      {tool?.inputs.map(i => (
        <label key={i.name}>{i.name}{i.required ? ' *' : ''}
          {i.enum ? (
            <select value={values[i.name] ?? ''} onChange={e => setValues({ ...values, [i.name]: e.target.value })}>
              <option value="">—</option>{i.enum.map(o => <option key={o}>{o}</option>)}
            </select>
          ) : (
            <input value={values[i.name] ?? ''} required={i.required} type={i.type === 'string' ? 'text' : 'number'} step="any"
              onChange={e => setValues({ ...values, [i.name]: e.target.value })} />
          )}
        </label>
      ))}
      <button>Run task</button>
      {msg && <div className="muted">{msg}</div>}
    </form>
  );
}

export default function TaskMonitor() {
  const { data: projects, reload } = usePoll(api.projects, 0);
  const { data: tools } = usePoll(api.tools, 0);
  const [projectId, setProjectId] = useState('');
  const [name, setName] = useState('');
  useEffect(() => { if (!projectId && projects?.length) setProjectId(projects[0].id); }, [projects, projectId]);
  const project = projects?.find((p: Project) => p.id === projectId);
  async function create(e: FormEvent) {
    e.preventDefault();
    const p = await api.createProject(name);
    setName(''); await reload(); setProjectId(p.id);
  }
  return (
    <section>
      <h1>Task Monitor</h1>
      <div className="row">
        <label>Project<select value={projectId} onChange={e => setProjectId(e.target.value)}>
          {projects?.map(p => <option key={p.id} value={p.id}>{p.name} ({p.role})</option>)}</select></label>
        <form onSubmit={create} className="row"><input placeholder="New project name" value={name} onChange={e => setName(e.target.value)} required /><button>Create</button></form>
      </div>
      {project && tools && project.role !== 'viewer' && <SubmitForm projectId={project.id} tools={tools.filter(t => t.integration === 'integrated')} />}
      {projectId && <TaskList projectId={projectId} />}
    </section>
  );
}
