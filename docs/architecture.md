# CareFlow Agent architecture

## Design goals

1. Keep facts and transactions deterministic.
2. Represent workflow progress explicitly rather than hiding it in chat history.
3. Make sensitive actions impossible without technical approval enforcement.
4. Preserve a complete, queryable audit trail.
5. Run reproducibly offline with synthetic data.
6. Keep deployment simple enough to inspect while preserving production migration paths.

## Logical architecture

```text
                         ┌─────────────────────────┐
                         │ React operations console │
                         │ inbox/approval/docs/eval │
                         └────────────┬────────────┘
                                      │ JSON over HTTPS
                         ┌────────────▼────────────┐
                         │ FastAPI application      │
                         │ auth/RBAC/tenancy/errors │
                         └────────────┬────────────┘
                                      │
                         ┌────────────▼────────────┐
                         │ Workflow orchestrator    │
                         │ durable state machine    │
                         └────────────┬────────────┘
                                      │
        ┌─────────────────────────────┼─────────────────────────────┐
        │                             │                             │
┌───────▼────────┐          ┌─────────▼─────────┐         ┌─────────▼────────┐
│ Agent layer     │          │ Tool gateway       │         │ Audit/event log   │
│ safety/intake/  │─────────►│ validation/authz/  │────────►│ ordered events    │
│ policy/docs/    │          │ idempotency/rbac   │         │ provenance        │
│ claims/verifier │          └─────────┬─────────┘         └──────────────────┘
└─────────────────┘                    │
                          ┌────────────┼───────────────┐
                    ┌─────▼─────┐ ┌────▼─────┐ ┌───────▼────────┐
                    │ FHIR fixtures│ Policy DB │ Operational DB │
                    └───────────┘ └──────────┘ └────────────────┘
```

## Backend modules

- `app/api`: API routers, authentication dependencies, RBAC enforcement.
- `app/workflow`: state definitions, transition validator, durable orchestrator.
- `app/agents`: role agents and deterministic offline LLM provider abstraction.
- `app/tools`: schema-validated deterministic tools and gateway enforcement.
- `app/services`: audit, policy retrieval, document intelligence, evaluation.
- `app/db`: SQLAlchemy models, session management, seed data, Alembic migrations.

## Frontend modules

- Dashboard: operating metrics and review queue summary.
- Workflow inbox: synthetic prior-auth creation and existing workflow list.
- Workflow detail: state, missing fields, evidence, artifact, approval controls, audit trace.
- Documents: upload, extraction fields, safety findings, review action.
- Claims workbench: denial analysis creation and workflow list.
- Evaluations: pass rate, trajectory correctness, approval compliance, audit completeness, cost.

## Data model

Core tables:

- `users`: tenant-scoped demo identities and roles.
- `workflows`: durable workflow type/status/state/version.
- `audit_events`: ordered immutable events for user actions, state transitions, agent steps, tool calls, approvals, and compensation.
- `approvals`: pending/approved/rejected review decisions.
- `documents`: object metadata, extraction output, confidence, safety findings, review state.
- `policies`: synthetic payer policy sections and structured requirements.
- `claims`: synthetic claims and denial remittance details.
- `tasks`: human review/follow-up tasks plus compensation metadata.
- `evaluation_runs`: benchmark metrics and per-scenario results.
- `idempotency_keys`: API/tool idempotent replay records.

## Agent architecture

Agents are role-scoped components orchestrated by the explicit state machine. They do not independently loop forever or invoke arbitrary tools.

| Agent | Responsibility |
|---|---|
| Safety/compliance router | Detect prompt injection and clinical-advice/out-of-scope requests before tool use |
| Supervisor/router | Select workflow template and record routing decision |
| Intake/data validation | Validate required inputs, patient, coverage, claim, denial code |
| Policy/evidence | Retrieve synthetic policy criteria with citations |
| Evidence gathering | Retrieve FHIR fixture facts and compare evidence to requirements |
| Documentation | Draft grounded prior-auth artifacts from verified facts and citations |
| Claims/denial analysis | Draft correction/appeal-preparation artifacts |
| Verification critic | Detect missing citations/facts/boundaries and route to review or revision |

The deterministic provider is intentionally conservative: it renders supplied facts and evidence rather than inventing novel facts. External LLM providers can be integrated behind the same provider interface, but evaluation does not depend on network access or secrets.

## Tool gateway enforcement

Every tool invocation passes through the gateway, which performs:

1. Tool existence and role authorization checks.
2. Pydantic input schema validation.
3. Sensitive-tool approval checks where applicable.
4. Idempotency lookup.
5. Deterministic implementation execution.
6. Output schema validation.
7. Latency/status metrics.
8. Sanitized audit logging with provenance.
9. Idempotency record insertion.

The LLM is not authoritative for patient identifiers, coverage, deadlines, claim status, procedure codes, or policy criteria.

## Deployment architecture

Local development uses SQLite and the filesystem object store. Docker Compose uses PostgreSQL, a persistent object-store volume, the API image, the web image, and optional Prometheus. The recommended cloud deployment path is:

- PostgreSQL-compatible managed database with backups and encryption.
- S3/GCS/Azure Blob object storage with retention and access logging.
- Redis or cloud API gateway for distributed rate limiting and idempotency coordination.
- OIDC/SAML identity provider instead of local demo passwords.
- Centralized log/metric/trace backend.
- Secrets manager and KMS-backed encryption.
- Network policy, private database endpoints, and WAF/API gateway.

## Scaling and reliability path

The current modular monolith is deliberate. If usage grows, the first extraction candidates are:

1. Document intelligence worker, because OCR/extraction is latency and resource intensive.
2. Workflow execution worker, because long-running retries should not occupy API requests.
3. Policy retrieval service, if corpus scale requires vector indexing and independent deployment.

Temporal or a durable task queue can replace in-request orchestration without changing the state machine, tool contracts, or audit model.
