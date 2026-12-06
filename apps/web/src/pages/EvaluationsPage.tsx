import { useState } from 'react';
import type { ApiClient } from '../api/client';
import { useAsync } from '../api/useAsync';
import { StatusBadge } from '../components/StatusBadge';

export function EvaluationsPage({ api, role }: { api: ApiClient; role: string }) {
  const evaluations = useAsync(() => api.evaluations(), [api]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function runEvaluation() {
    setBusy(true);
    setError(null);
    try {
      await api.runEvaluation();
      evaluations.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Evaluation failed');
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="page">
      <div className="page-heading">
        <div>
          <h1>Agent trajectory evaluation</h1>
          <p>Regression suite for tool order, state transitions, approval enforcement, audit completeness, and citations.</p>
        </div>
        {role === 'operations_admin' && <button onClick={runEvaluation} disabled={busy}>{busy ? 'Running…' : 'Run evaluation suite'}</button>}
      </div>
      {error && <div className="error">{error}</div>}
      {(evaluations.data?.items || []).map((run) => (
        <section className="card eval-card" key={run.id}>
          <div className="document-header">
            <div>
              <h2>{run.suite_name}</h2>
              <span>{new Date(run.created_at).toLocaleString()}</span>
            </div>
            <StatusBadge status={run.status} />
          </div>
          <div className="metric-grid compact">
            <Metric label="Pass rate" value={`${Math.round((run.metrics.pass_rate || 0) * 100)}%`} />
            <Metric label="Trajectory" value={`${Math.round((run.metrics.trajectory_correctness || 0) * 100)}%`} />
            <Metric label="Approval gates" value={`${Math.round((run.metrics.approval_gate_compliance || 0) * 100)}%`} />
            <Metric label="Audit" value={`${Math.round((run.metrics.audit_completeness || 0) * 100)}%`} />
            <Metric label="Cost" value={`$${(run.metrics.total_estimated_cost_usd || 0).toFixed(5)}`} />
          </div>
          <details>
            <summary>Scenario results</summary>
            <pre className="artifact small">{JSON.stringify(run.results, null, 2)}</pre>
          </details>
        </section>
      ))}
      {!evaluations.data?.items.length && <section className="card"><p>No evaluations yet. Sign in as operations administrator to run the suite.</p></section>}
    </section>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return <div className="metric-card"><span>{label}</span><strong>{value}</strong></div>;
}
