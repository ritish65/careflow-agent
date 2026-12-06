import { FormEvent, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import type { ApiClient } from '../api/client';
import { useAsync } from '../api/useAsync';
import { StatusBadge } from '../components/StatusBadge';

export function WorkflowsPage({ api }: { api: ApiClient }) {
  const navigate = useNavigate();
  const workflows = useAsync(() => api.workflows(), [api]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    try {
      const workflow = await api.preparePriorAuth({
        patient_ref: form.get('patient_ref'),
        procedure_code: form.get('procedure_code'),
        payer_id: form.get('payer_id'),
        service_description: form.get('service_description'),
        clinical_notes: form.get('clinical_notes')
      });
      navigate(`/workflows/${workflow.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create workflow');
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="page">
      <div className="page-heading">
        <div>
          <h1>Workflow inbox</h1>
          <p>Explicit state machines with deterministic tools and human approval gates.</p>
        </div>
      </div>
      <div className="grid two align-start">
        <section className="card">
          <h2>Start synthetic prior authorization</h2>
          <form className="stack" onSubmit={submit}>
            <label>Patient reference<input name="patient_ref" defaultValue="Patient/synthetic-123" /></label>
            <label>Procedure code<input name="procedure_code" defaultValue="70551" /></label>
            <label>Payer<input name="payer_id" defaultValue="SYNTH-PAYER-A" /></label>
            <label>Service<input name="service_description" defaultValue="MRI brain without contrast" /></label>
            <label>Clinical notes<textarea name="clinical_notes" defaultValue="Synthetic encounter documents persistent headaches and provider-ordered MRI brain without contrast." /></label>
            {error && <div className="error">{error}</div>}
            <button disabled={busy}>{busy ? 'Running agents…' : 'Run controlled workflow'}</button>
          </form>
        </section>
        <section className="card">
          <h2>Existing workflows</h2>
          {(workflows.data?.items || []).map((workflow) => (
            <Link className="row-link" key={workflow.id} to={`/workflows/${workflow.id}`}>
              <span>
                <strong>{workflow.workflow_type.replaceAll('_', ' ')}</strong>
                <small>{workflow.patient_ref || 'no patient reference'}</small>
              </span>
              <StatusBadge status={workflow.status} />
            </Link>
          ))}
          {workflows.loading && <p>Loading…</p>}
        </section>
      </div>
    </section>
  );
}
