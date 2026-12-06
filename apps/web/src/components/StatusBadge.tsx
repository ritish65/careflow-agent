export function StatusBadge({ status }: { status: string }) {
  const tone = status.includes('failed') || status.includes('rejected') || status === 'escalated'
    ? 'danger'
    : status === 'completed' || status === 'approved' || status === 'passed'
      ? 'success'
      : status.includes('awaiting') || status === 'pending'
        ? 'warning'
        : 'neutral';
  return <span className={`badge badge-${tone}`}>{status.replaceAll('_', ' ')}</span>;
}
