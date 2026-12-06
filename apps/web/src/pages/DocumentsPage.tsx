import { useState } from 'react';
import type { ApiClient } from '../api/client';
import { useAsync } from '../api/useAsync';
import { StatusBadge } from '../components/StatusBadge';

export function DocumentsPage({ api, role }: { api: ApiClient; role: string }) {
  const documents = useAsync(() => api.documents(), [api]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const canReview = role === 'reviewer' || role === 'operations_admin';

  async function upload(file: File | null) {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      await api.uploadDocument(file);
      documents.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setBusy(false);
    }
  }

  async function approve(id: string) {
    try {
      await api.reviewDocument(id, { corrections: {}, review_status: 'approved', notes: 'Reviewed in synthetic demo.' });
      documents.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Review failed');
    }
  }

  return (
    <section className="page">
      <div className="page-heading">
        <div>
          <h1>Document intelligence</h1>
          <p>Validation, classification, extraction, confidence scoring, PHI redaction, and review routing.</p>
        </div>
        <label className="upload-button">
          {busy ? 'Processing…' : 'Upload .txt/.pdf'}
          <input type="file" accept=".txt,.pdf,text/plain,application/pdf" onChange={(event) => upload(event.target.files?.[0] || null)} hidden />
        </label>
      </div>
      {error && <div className="error">{error}</div>}
      <div className="document-grid">
        {(documents.data?.items || []).map((document) => (
          <article className="card document-card" key={document.id}>
            <div className="document-header">
              <div>
                <h2>{document.filename}</h2>
                <span>{document.document_type} · confidence {Math.round(document.confidence * 100)}%</span>
              </div>
              <StatusBadge status={document.requires_review ? 'pending' : document.review_status} />
            </div>
            {!!document.safety_findings.length && <div className="warning">{document.safety_findings.length} safety/PHI finding(s) detected</div>}
            {!!document.extraction.review_reasons?.length && <p className="muted">{document.extraction.review_reasons.join('; ')}</p>}
            <table>
              <tbody>
                {(document.extraction.fields || []).slice(0, 7).map((field) => (
                  <tr key={field.name}>
                    <td>{field.name}</td>
                    <td>{field.value || '—'}</td>
                    <td>{Math.round(field.confidence * 100)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {canReview && document.requires_review && <button onClick={() => approve(document.id)}>Approve extraction</button>}
          </article>
        ))}
      </div>
    </section>
  );
}
