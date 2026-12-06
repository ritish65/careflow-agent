import { Link } from 'react-router-dom';
import type { ApiClient } from '../api/client';
import { useAsync } from '../api/useAsync';
import { StatusBadge } from '../components/StatusBadge';

export function DashboardPage({ api }: { api: ApiClient }) {
  const workflows = useAsync(() => api.workflows(), [api]);
  const documents = useAsync(() => api.documents(), [api]);
  const tasks = useAsync(() => api.reviewTasks(), [api]);
  const evaluations = useAsync(() => api.evaluations(), [api]);
  const items = workflows.data?.items || [];
  const awaiting = items.filter((workflow) => workflow.status === 'awaiting_human_review');
  const latestEval = evaluations.data?.items?.[0];

  return (
    <section className="page">
      <div className="page-heading">
        <div>
          <h1>Operations dashboard</h1>
          <p>Controlled agentic workflows, human approval queues, and auditability.</p>
        </div>
        <Link className="button" to="/workflows">Create workflow</Link>
      </div>
      <div className="metric-grid">
        <Metric label="Workflows" value={workflows.data?.total ?? '—'} detail={`${awaiting.length} awaiting review`} />
        <Metric label="Documents" value={documents.data?.total ?? '—'} detail="synthetic document intelligence" />
        <Metric label="Open review tasks" value={tasks.data?.total ?? '—'} detail="human-in-the-loop queue" />
        <Metric label="Latest eval pass rate" value={latestEval ? `${Math.round((latestEval.metrics.pass_rate || 0) * 100)}%` : '—'} detail={latestEval?.status || 'not run'} />
      </div>
      <div className="grid two">
        <section className="card">
          <h2>Workflow inbox</h2>
          {workflows.loading && <p>Loading…</p>}
          {items.slice(0, 6).map((workflow) => (
            <Link className="row-link" key={workflow.id} to={`/workflows/${workflow.id}`}>
              <span>{workflow.workflow_type.replaceAll('_', ' ')}</span>
              <StatusBadge status={workflow.status} />
            </Link>
          ))}
        </section>
        <section className="card">
          <h2>Human review queue</h2>
          {(tasks.data?.items || []).slice(0, 6).map((task) => (
            <div className="task-row" key={task.id}>
              <div>
                <strong>{task.title}</strong>
                <span>{task.assigned_role}</span>
              </div>
              <StatusBadge status={task.status} />
            </div>
          ))}
          {!tasks.data?.items.length && <p>No open review tasks.</p>}
        </section>
      </div>
    </section>
  );
}

function Metric({ label, value, detail }: { label: string; value: string | number; detail: string }) {
  return (
    <div className="metric-card">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{detail}</small>
    </div>
  );
}
