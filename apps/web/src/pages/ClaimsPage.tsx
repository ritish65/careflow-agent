import { FormEvent, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import type { ApiClient } from '../api/client';
import { useAsync } from '../api/useAsync';
import { StatusBadge } from '../components/StatusBadge';

export function ClaimsPage({ api }: { api: ApiClient }) {
  const navigate = useNavigate();
  const workflows = useAsync(() => api.workflows(), [api]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const claimWorkflows = (workflows.data?.items || []).filter((workflow) => workflow.workflow_type === 'claim_denial_analysis');

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    try {
      const workflow = await api.analyzeClaim({ claim_number: form.get('claim_number'), notes: form.get('notes') });
      navigate(`/workflows/${workflow.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Claim analysis failed');
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="page">
      <div className="page-heading">
        <div>
          <h1>Claims denial workbench</h1>
          <p>Normalize denial codes, compare documentation to policy, and draft grounded correction artifacts.</p>
        </div>
      </div>
      <div className="grid two align-start">
        <section className="card">
          <h2>Analyze synthetic denial</h2>
          <form className="stack" onSubmit={submit}>
            <label>Claim number<input name="claim_number" defaultValue="SYNTH-CLM-1001" /></label>
            <label>Notes<textarea name="notes" placeholder="Optional operational notes" /></label>
            {error && <div className="error">{error}</div>}
            <button disabled={busy}>{busy ? 'Analyzing…' : 'Analyze denial'}</button>
          </form>
          <div className="info-box">
            Fixture claims: SYNTH-CLM-1001 (CO-50 medical necessity) and SYNTH-CLM-1002 (CO-16 missing information).
          </div>
        </section>
        <section className="card">
          <h2>Denial workflows</h2>
          {claimWorkflows.map((workflow) => (
            <Link className="row-link" key={workflow.id} to={`/workflows/${workflow.id}`}>
              <span>
                <strong>{String(workflow.state.inputs?.claim_number || workflow.id)}</strong>
                <small>{workflow.patient_ref || 'patient resolved during intake'}</small>
              </span>
              <StatusBadge status={workflow.status} />
            </Link>
          ))}
        </section>
      </div>
    </section>
  );
}
