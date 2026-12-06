# API reference summary

Interactive OpenAPI documentation is available at `/docs` in non-production environments.

## Conventions

- Authentication: `Authorization: Bearer <token>`
- Tenant isolation: inferred from authenticated user, never trusted from client input
- Errors: JSON objects with `code`, `message`, `details`, and `request_id`
- Idempotency: `Idempotency-Key` supported on workflow creation; controlled tools use deterministic keys
- API prefix: `/v1`

## Auth

### `POST /auth/login`

```json
{"email":"coordinator@careflow.demo","password":"CareflowDemo!2026"}
```

Returns an access token. Demo credentials are local-only.

### `GET /auth/me`

Returns current user identity, tenant, and role.

## Workflows

### `POST /workflows`

Creates and executes a controlled workflow until a blocking state.

```json
{
  "workflow_type": "prior_authorization",
  "patient_ref": "Patient/synthetic-123",
  "inputs": {
    "patient_ref": "Patient/synthetic-123",
    "procedure_code": "70551",
    "payer_id": "SYNTH-PAYER-A",
    "service_description": "MRI brain without contrast",
    "clinical_notes": "Synthetic encounter documents persistent headaches."
  }
}
```

### `GET /workflows`

Query parameters: `status`, `workflow_type`, `limit`, `offset`.

### `GET /workflows/{workflow_id}`

Returns durable workflow state, evidence, artifacts, approval, cost, tool calls, deadlines, errors, and version.

### `POST /workflows/{workflow_id}/actions`

Supported actions:

- `resume`
- `retry`
- `cancel`
- `update_inputs`
- `revise`

### `POST /workflows/{workflow_id}/approvals`

```json
{"decision":"approved","notes":"Synthetic approval"}
```

Only `reviewer` and `operations_admin` roles may decide approvals.

## Convenience endpoints

- `POST /prior-auth/prepare`
- `POST /claims/analyze`

These create typed workflows using the same orchestrator and safety controls.

## Documents

- `POST /documents` multipart upload: `.txt` or `.pdf`
- `GET /documents`
- `GET /documents/{document_id}`
- `POST /documents/{document_id}/review`

Review request:

```json
{
  "corrections": {"procedure_code":"70551"},
  "review_status":"corrected",
  "notes":"Synthetic correction"
}
```

## Policies, audit, evaluation, review

- `GET /policies/search?query=medical%20necessity&procedure_code=70551`
- `GET /audit/workflows/{workflow_id}`
- `POST /evals/agent-trajectories`
- `GET /evals`
- `GET /evals/{evaluation_id}`
- `GET /review/tasks`
- `POST /review/tasks/{task_id}/complete`

## Health and metrics

- `GET /health/live`
- `GET /health/ready`
- `GET /metrics`

`/metrics` should be restricted to internal monitoring networks in production.
