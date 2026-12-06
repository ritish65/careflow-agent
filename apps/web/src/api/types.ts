export interface User {
  id: string;
  tenant_id: string;
  email: string;
  full_name: string;
  role: string;
}

export interface Workflow {
  id: string;
  tenant_id: string;
  workflow_type: string;
  status: string;
  patient_ref: string | null;
  requesting_user_id: string;
  state: {
    inputs: Record<string, unknown>;
    missing_fields?: string[];
    errors?: Array<{ code?: string; message?: string }>;
    policy_evidence?: Array<{ citation: string; title: string; retrieval_score?: number }>;
    policy_requirements?: Array<{ requirement_id: string; description: string }>;
    missing_documentation?: Array<{ requirement_id?: string; description?: string; reason?: string }>;
    draft_artifacts?: Array<{
      artifact_id: string;
      artifact_type: string;
      content: string;
      citations: string[];
      status: string;
      confidence?: number;
    }>;
    approval?: { required: boolean; status: string; approval_id?: string };
    agent_steps?: Array<Record<string, unknown>>;
    tool_calls?: Array<{ tool: string; event_id: string; provenance?: string }>;
    deadlines?: Array<{ deadline: string; reason: string }>;
    cost?: { total_usd?: number; input_tokens?: number; output_tokens?: number };
    [key: string]: unknown;
  };
  version: number;
  created_at: string;
  updated_at: string;
}

export interface AuditEvent {
  id: string;
  event_type: string;
  actor_type: string;
  actor_id: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface DocumentItem {
  id: string;
  filename: string;
  document_type: string;
  confidence: number;
  requires_review: boolean;
  review_status: string;
  extraction: {
    fields?: Array<{ name: string; value: string | null; confidence: number; validation_status: string }>;
    review_reasons?: string[];
  };
  safety_findings: Array<Record<string, unknown>>;
  created_at: string;
}

export interface EvaluationRun {
  id: string;
  suite_name: string;
  status: string;
  metrics: Record<string, number>;
  results: Array<Record<string, unknown>>;
  created_at: string;
}

export interface TaskItem {
  id: string;
  title: string;
  description: string;
  status: string;
  assigned_role: string;
  workflow_id: string | null;
  due_at: string | null;
}
