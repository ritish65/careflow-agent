import type { AuditEvent, DocumentItem, EvaluationRun, TaskItem, User, Workflow } from './types';

const API_PREFIX = '/v1';

export class ApiError extends Error {
  constructor(public status: number, message: string, public details?: unknown) {
    super(message);
  }
}

async function parseResponse<T>(response: Response): Promise<T> {
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) {
    throw new ApiError(response.status, data?.message || response.statusText, data?.details);
  }
  return data as T;
}

export class ApiClient {
  constructor(private token: string | null) {}

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers = new Headers(init.headers);
    if (this.token) headers.set('Authorization', `Bearer ${this.token}`);
    if (init.body && !headers.has('Content-Type') && !(init.body instanceof FormData)) {
      headers.set('Content-Type', 'application/json');
    }
    const response = await fetch(`${API_PREFIX}${path}`, { ...init, headers });
    return parseResponse<T>(response);
  }

  async login(email: string, password: string): Promise<string> {
    const data = await parseResponse<{ access_token: string }>(
      await fetch(`${API_PREFIX}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password })
      })
    );
    return data.access_token;
  }

  me = () => this.request<User>('/auth/me');
  workflows = () => this.request<{ items: Workflow[]; total: number }>('/workflows');
  workflow = (id: string) => this.request<Workflow>(`/workflows/${id}`);
  workflowAudit = (id: string) => this.request<AuditEvent[]>(`/audit/workflows/${id}`);
  createWorkflow = (payload: unknown) =>
    this.request<Workflow>('/workflows', { method: 'POST', body: JSON.stringify(payload) });
  preparePriorAuth = (payload: unknown) =>
    this.request<Workflow>('/prior-auth/prepare', { method: 'POST', body: JSON.stringify(payload) });
  analyzeClaim = (payload: unknown) =>
    this.request<Workflow>('/claims/analyze', { method: 'POST', body: JSON.stringify(payload) });
  workflowAction = (id: string, payload: unknown) =>
    this.request<Workflow>(`/workflows/${id}/actions`, { method: 'POST', body: JSON.stringify(payload) });
  decideApproval = (id: string, decision: 'approved' | 'rejected', notes: string) =>
    this.request(`/workflows/${id}/approvals`, { method: 'POST', body: JSON.stringify({ decision, notes }) });

  documents = () => this.request<{ items: DocumentItem[]; total: number }>('/documents');
  uploadDocument = (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return this.request<DocumentItem>('/documents', { method: 'POST', body: form });
  };
  reviewDocument = (id: string, payload: unknown) =>
    this.request<DocumentItem>(`/documents/${id}/review`, { method: 'POST', body: JSON.stringify(payload) });

  reviewTasks = () => this.request<{ items: TaskItem[]; total: number }>('/review/tasks');
  completeTask = (id: string) => this.request<TaskItem>(`/review/tasks/${id}/complete`, { method: 'POST' });
  evaluations = () => this.request<{ items: EvaluationRun[]; total: number }>('/evals');
  runEvaluation = () =>
    this.request<EvaluationRun>('/evals/agent-trajectories', {
      method: 'POST',
      body: JSON.stringify({ suite_name: 'agent_trajectories' })
    });
}
