/**
 * Page: Login - email/password sign-in against /api/v1/auth/login; stores the session token.
 * Tests: src/__tests__/app.test.tsx
 */
import { FormEvent, useState } from 'react';
import { api, setToken } from '../api/client';

export default function Login({ onDone }: { onDone: () => void }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try { setToken((await api.login(email, password)).token); onDone(); }
    catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }
  return (
    <div className="login">
      <form onSubmit={submit} className="card">
        <h1>UIP Console</h1>
        <p className="muted">Unified Intelligence Platform</p>
        <label>Email<input type="email" value={email} onChange={e => setEmail(e.target.value)} required /></label>
        <label>Password<input type="password" value={password} onChange={e => setPassword(e.target.value)} required /></label>
        {error && <div className="error">{error}</div>}
        <button disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
      </form>
    </div>
  );
}
