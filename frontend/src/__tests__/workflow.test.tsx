/**
 * Workflow-screen tests: definition/inputs parsing and validation (pure), the run summary, and the tool
 * requirements panel rendering the contract the worker executes.
 */
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, test, vi } from 'vitest';
import type { RunDetailPayload, ToolDetail } from '../api/client';
import RunDetail from '../pages/RunDetail';
import Workflows from '../pages/Workflows';
import { ToolRequirements } from '../pages/ToolCenter';
import { parseJSON, summarizeRun, validateDefinition } from '../lib/workflow';

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const json = (body: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } }));

test('parseJSON accepts an object and explains invalid input', () => {
  expect(parseJSON('{"a":1}')).toEqual({ ok: true, value: { a: 1 } });
  expect(parseJSON('   ')).toEqual({ ok: true, value: {} });
  const bad = parseJSON('{oops');
  expect(bad.ok).toBe(false);
  expect(parseJSON('[1,2]')).toEqual({ ok: false, error: 'must be a JSON object' });
});

test('validateDefinition catches duplicates and unknown dependencies', () => {
  expect(validateDefinition({ steps: [{ id: 'a', tool: 't' }] })).toBeNull();
  expect(validateDefinition({ steps: [] })).toMatch(/at least one step/);
  expect(validateDefinition({ steps: [{ id: 'a', tool: 't' }, { id: 'a', tool: 't' }] })).toMatch(/duplicate/);
  expect(validateDefinition({ steps: [{ id: 'a', tool: 't', needs: ['x'] }] })).toMatch(/unknown step x/);
});

test('summarizeRun counts success, failure and active steps', () => {
  const run = { steps: { a: { state: 'succeeded' }, b: { state: 'failed' }, c: { state: 'running' } } } as unknown as RunDetailPayload;
  expect(summarizeRun(run)).toEqual({ total: 3, done: 1, failed: 1, text: '1/3 succeeded, 1 failed, 1 active' });
});

test('tool requirements render inputs, limits and network policy', () => {
  const detail: ToolDetail = {
    id: 'virustotal.yara', version: '4.6.0', manifest_sha256: 'a'.repeat(64),
    requirements: { resources: { cpu_seconds: 120, memory_mb: 256, timeout_seconds: 120, max_parallel: 2 },
      system: { os: ['linux'] }, network: { requires_internet: false, declared_destinations: [] }, secrets: [] },
    status: { integration: 'integrated', runtime: 'installed', verification: 'verified' }, adapter: 'cli',
    manifest: { name: 'YARA', license: { spdx: 'BSD-3-Clause' }, source: { commit: '4d25502506a3681f85ca' },
      inputs: [{ name: 'rules', type: 'file', required: true, max_bytes: 1048576 }, { name: 'target', type: 'file', required: true }] },
  };
  render(<ToolRequirements detail={detail} />);
  expect(screen.getByText(/120 s CPU/)).toBeTruthy();
  expect(screen.getByText('no egress')).toBeTruthy();
  expect(screen.getByText('rules')).toBeTruthy();
  expect(screen.getByText('≤ 1048576 bytes')).toBeTruthy();
  expect(screen.getByText(/BSD-3-Clause/)).toBeTruthy();
});

test('run detail shows per-step states and links each step to its task', async () => {
  const run: RunDetailPayload = {
    id: 'run-1234567890', state: 'succeeded', workflow_id: 'wf-1', created_at: '2026-12-08T00:00:00Z',
    updated_at: '2026-12-08T00:01:00Z', inputs: { target: 'sample.bin' },
    steps: { scan: { state: 'succeeded', attempt: 1, error: null, output: { text: 'MATCHER /tmp/x' } },
             record: { state: 'succeeded', attempt: 1, error: null, output: { text: 'ok' } } },
    events: [{ at: 1, step: 'scan', event: 'step.succeeded' }],
    tasks: [{ id: 'task-abcdef12', step_id: 'scan', tool_id: 'virustotal.yara', state: 'succeeded', error_code: null,
      started_at: null, finished_at: null }],
  };
  vi.stubGlobal('fetch', vi.fn(() => json(run)));
  render(<MemoryRouter><RunDetail /></MemoryRouter>);
  expect(await screen.findByText('scan')).toBeTruthy();
  expect(screen.getByText('task-abc')).toBeTruthy();
  expect(screen.getByText(/2\/2 succeeded/)).toBeTruthy();
});

test('workflows page lists definitions and starts a run for the selected project', async () => {
  const calls: { url: string; init?: RequestInit }[] = [];
  const fetchMock = vi.fn((url: string, init?: RequestInit) => {
    calls.push({ url, init });
    if (url.endsWith('/projects')) return json([{ id: 'p1', name: 'acceptance', role: 'owner' }]);
    if (url.endsWith('/workflows')) return json([{ id: 'w1', name: 'scan-then-report', version: 1, steps: 2, created_at: '2026-12-08T00:00:00Z' }]);
    if (url.endsWith('/runs?project_id=p1')) return json([]);
    if (url.endsWith('/workflows/w1/runs')) return json({ id: 'run-1', state: 'pending' }, 201);
    return json({});
  });
  vi.stubGlobal('fetch', fetchMock);
  render(<MemoryRouter><Workflows /></MemoryRouter>);
  expect(await screen.findByText('scan-then-report')).toBeTruthy();
  const start = await screen.findByText('Start run');
  fireEvent.click(start);
  await waitFor(() => {
    const post = calls.find(c => c.url.endsWith('/workflows/w1/runs'));
    expect(post?.init?.method).toBe('POST');
    expect(JSON.parse(String(post?.init?.body))).toEqual({ project_id: 'p1', inputs: {} });
  });
});
