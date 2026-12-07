/**
 * UI tests (jsdom, fetch stubbed at the network boundary): login posts credentials and stores the token;
 * TaskList renders tasks returned by the API with state badges and links to the detail page.
 */
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, test, vi } from 'vitest';
import { getToken } from '../api/client';
import Login from '../pages/Login';
import { TaskList } from '../pages/TaskMonitor';

afterEach(() => { cleanup(); vi.unstubAllGlobals(); localStorage.clear(); });

const json = (body: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } }));

test('login stores the session token', async () => {
  const fetchMock = vi.fn(() => json({ token: 'tok-123' }));
  vi.stubGlobal('fetch', fetchMock);
  const done = vi.fn();
  const { container } = render(<Login onDone={done} />);
  fireEvent.change(container.querySelector('input[type=email]')!, { target: { value: 'a@example.com' } });
  fireEvent.change(container.querySelector('input[type=password]')!, { target: { value: 'pw-long-enough' } });
  fireEvent.click(screen.getByText('Sign in'));
  await waitFor(() => expect(done).toHaveBeenCalled());
  expect(getToken()).toBe('tok-123');
  expect(fetchMock).toHaveBeenCalledWith('/api/v1/auth/login', expect.objectContaining({ method: 'POST' }));
});

test('login shows backend error', async () => {
  vi.stubGlobal('fetch', vi.fn(() => json({ detail: 'invalid credentials' }, 401)));
  const { container } = render(<Login onDone={() => {}} />);
  fireEvent.change(container.querySelector('input[type=email]')!, { target: { value: 'a@example.com' } });
  fireEvent.change(container.querySelector('input[type=password]')!, { target: { value: 'x' } });
  fireEvent.click(screen.getByText('Sign in'));
  expect(await screen.findByText('invalid credentials')).toBeTruthy();
});

test('task list renders states and links', async () => {
  vi.stubGlobal('fetch', vi.fn(() => json([{ id: 'abcdef1234', tool_id: 'uip.demo.echo', state: 'succeeded', attempt: 1, max_attempts: 2, created_at: '2026-12-07T00:00:00Z', error_code: null }])));
  render(<MemoryRouter><TaskList projectId="p1" /></MemoryRouter>);
  expect(await screen.findByText('succeeded')).toBeTruthy();
  expect(screen.getByText('abcdef12').getAttribute('href')).toBe('/tasks/abcdef1234');
});
