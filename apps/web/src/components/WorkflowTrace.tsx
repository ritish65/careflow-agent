import type { AuditEvent } from '../api/types';

export function WorkflowTrace({ events }: { events: AuditEvent[] }) {
  return (
    <div className="trace">
      {events.map((event) => (
        <article key={event.id} className="trace-item">
          <div className="trace-marker" />
          <div>
            <div className="trace-title">
              <strong>{event.event_type.replaceAll('_', ' ')}</strong>
              <span>{event.actor_type}:{event.actor_id}</span>
            </div>
            <p>{summarize(event)}</p>
            <time>{new Date(event.created_at).toLocaleString()}</time>
          </div>
        </article>
      ))}
    </div>
  );
}

function summarize(event: AuditEvent): string {
  const payload = event.payload || {};
  if (event.event_type === 'tool_call') {
    return `${payload.tool} · provenance ${payload.provenance || 'tool-gateway'}`;
  }
  if (event.event_type === 'state_transition') {
    return `${payload.from_status} → ${payload.to_status}${payload.reason ? ` · ${payload.reason}` : ''}`;
  }
  if (event.event_type === 'agent_step') {
    return String(payload.action || 'agent step');
  }
  if (event.event_type === 'approval_decision') {
    return `Human decision: ${payload.decision}`;
  }
  return JSON.stringify(payload).slice(0, 180);
}
