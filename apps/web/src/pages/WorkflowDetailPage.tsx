import { useState } from 'react';
import { useParams } from 'react-router-dom';
import type { ApiClient } from '../api/client';
import { useAsync } from '../api/useAsync';
import { StatusBadge } from '../components/StatusBadge';
import { WorkflowTrace } from '../components/WorkflowTrace';

export function WorkflowDetailPage({ api, role }: { api: ApiClient; role: string }) {
  const { id = '' } = useParams();
  const workflow = useAsync(() => api.workflow(id), [api, id]);
  const audit = useAsync(() => api.workflowAudit(id), [api, id]);
  const [notes, setNotes] = useState('Approved for synthetic demo workflow.');
  const [error, setError] = useState<string | null>(null);
  const data = workflow.data;
  const artifact = data?.state.draft_artifacts?.at(-1);
  const canReview = (role === 'reviewer' || role === 'operations_admin') && data?.status === 'awaiting_human_review';

  async function runAction(action: string) {
    if (!data) return;
    setError(null);
    try {
      await api.workflowAction(data.id, { action, reason: `UI action: ${action}` });
      workflow.reload();
      audit.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Action failed');
    }
  }

  async function decide(decision: 'approved' | 'rejected') {
    if (!data) return;
    setError(null);
    try {
      await api.decideApproval(data.id, decision, notes);
      workflow.reload();
      audit.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Approval decision failed');
    }
  }

  if (workflow.loading) return <section className="page"><p>Loading workflow…</p></section>;
  if (!data) return <section className="page"><div className="error">{workflow.error || 'Workflow not found'}</div></section>;

  return (
    <section className="page">
      <div className="page-heading">
        <div>
          <h1>{data.workflow_type.replaceAll('_', ' ')}</h1>
          <p>{data.id} · version {data.version}</p>
        </div>
        <StatusBadge status={data.status} />
      </div>
      {error && <div className="error">{error}</div>}
      <div className="grid two align-start">
        <div className="stack-large">
          <section className="card">
            <h2>Workflow state</h2>
            <dl className="facts">
              <dt>Patient</dt><dd>{data.patient_ref || '—'}</dd>
              <dt>Approval</dt><dd>{data.state.approval?.status || 'not requested'}</dd>
              <dt>Missing fields</dt><dd>{data.state.missing_fields?.join(', ') || 'none'}</dd>
              <dt>Estimated cost</dt><dd>${(data.state.cost?.total_usd || 0).toFixed(6)}</dd>
              <dt>Tokens</dt><dd>{data.state.cost?.input_tokens || 0} in / {data.state.cost?.output_tokens || 0} out</dd>
            </dl>
            {(data.state.errors || []).map((item, index) => <div className="warning" key={index}>{item.message || item.code}</div>)}
            <div className="button-row">
              <button className="secondary" onClick={() => runAction('resume')}>Resume</button>
              <button className="secondary" onClick={() => runAction('retry')}>Retry</button>
              <button className="secondary" onClick={() => runAction('revise')}>Revise</button>
              <button className="danger" onClick={() => runAction('cancel')}>Cancel</button>
            </div>
          </section>
          {canReview && (
            <section className="card approval-card">
              <h2>Human approval gate</h2>
              <p>The workflow is technically blocked until a designated reviewer approves or rejects the artifact.</p>
              <textarea value={notes} onChange={(event) => setNotes(event.target.value)} />
              <div className="button-row">
                <button onClick={() => decide('approved')}>Approve</button>
                <button className="danger" onClick={() => decide('rejected')}>Reject</button>
              </div>
            </section>
          )}
          {artifact && (
            <section className="card">
              <h2>Draft artifact</h2>
              <div className="artifact-meta">
                <StatusBadge status={artifact.status} />
                <span>{artifact.artifact_type}</span>
              </div>
              <pre className="artifact">{artifact.content}</pre>
            </section>
          )}
        </div>
        <div className="stack-large">
          <section className="card">
            <h2>Policy evidence</h2>
            {(data.state.policy_evidence || []).map((item) => (
              <div className="evidence" key={item.citation}>
                <strong>{item.title}</strong>
                <span>{item.citation}</span>
              </div>
            ))}
            <h3>Missing documentation</h3>
            {(data.state.missing_documentation || []).map((item, index) => (
              <div className="warning" key={index}>{item.description || item.reason}</div>
            ))}
            {!data.state.missing_documentation?.length && <p>No missing documentation detected.</p>}
          </section>
          <section className="card">
            <h2>Agent trace and audit log</h2>
            <WorkflowTrace events={audit.data || []} />
          </section>
        </div>
      </div>
    </section>
  );
}
