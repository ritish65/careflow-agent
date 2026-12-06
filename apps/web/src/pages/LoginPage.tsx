import { FormEvent, useState } from 'react';

export function LoginPage({ onLogin }: { onLogin: (email: string, password: string) => Promise<void> }) {
  const [email, setEmail] = useState('coordinator@careflow.demo');
  const [password, setPassword] = useState('CareflowDemo!2026');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await onLogin(email, password);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-page">
      <form className="login-card" onSubmit={submit}>
        <div className="brand-mark large">CF</div>
        <h1>CareFlow Agent</h1>
        <p>Production-style healthcare operations workflows using synthetic data only.</p>
        <label>
          Demo email
          <input value={email} onChange={(event) => setEmail(event.target.value)} />
        </label>
        <label>
          Demo password
          <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} />
        </label>
        {error && <div className="error">{error}</div>}
        <button disabled={loading}>{loading ? 'Signing in…' : 'Sign in'}</button>
        <small>
          Demo users: coordinator@, reviewer@, claims@, auditor@, admin@careflow.demo. Never use real PHI.
        </small>
      </form>
    </div>
  );
}
