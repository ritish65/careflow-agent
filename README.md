# CareFlow Agent

CareFlow Agent is a production-style healthcare operations multi-agent workflow platform. It automates administrative preparation work—prior-authorization packet preparation, claim-denial analysis, document intake, evidence assembly, human review routing, and audit tracing—using **synthetic data only**.

The system is intentionally designed as an operations and documentation copilot, not an autonomous clinician. It does **not** diagnose, prescribe, submit external payer transactions, or finalize sensitive artifacts without explicit human approval.

## What this demonstrates

- Explicit long-running workflow state machines rather than unconstrained agent loops
- Planner-style role agents: safety router, supervisor, intake validator, policy/evidence agent, documentation agent, claims analyst, verification critic
- Deterministic tool gateway for facts, validation, deadlines, FHIR-like fixtures, policies, claims, and document extraction
- Technical human approval gates for sensitive finalization actions
- Durable workflow state, audit events, idempotency keys, recovery-oriented retry/resume actions, and compensation for reversible tasks
- Synthetic FHIR R4-like fixtures, synthetic payer policies, and synthetic claim denials
- Document classification, field extraction, confidence scoring, PHI redaction, prompt-injection detection, and review queues
- RBAC, tenant isolation, JWT authentication, security headers, input validation, rate limiting, and auditability
- Agent trajectory regression evaluation, citation coverage, approval compliance, audit completeness, latency/cost instrumentation
- React operations console with dashboard, workflow inbox, approval interface, document review, claims workbench, evaluation dashboard, and agent trace viewer
- FastAPI OpenAPI, Prometheus metrics, Alembic migrations, Docker Compose deployment, and CI workflow

## Important safety boundary

This repository is a software engineering reference implementation and portfolio-grade demo. It is **not** a HIPAA-compliant product, not a medical device, and not ready for real patient data without organizational compliance work, a security assessment, infrastructure hardening, legal review, clinical governance, and validated integrations. Never place real PHI in this repository, local database, screenshots, logs, prompts, or demo fixtures.

## Architecture

```text
React operations console
  ├─ dashboard / inbox / approvals / documents / claims / traces / evals
  └─ FastAPI API
       ├─ JWT auth + RBAC + tenant isolation + rate limiting
       ├─ workflow orchestrator
       │    ├─ explicit state machine
       │    ├─ role agents
       │    ├─ fixed step/revision budgets
       │    └─ human approval checkpoint
       ├─ deterministic tool gateway
       │    ├─ schema validation
       │    ├─ authorization
       │    ├─ idempotency
       │    ├─ provenance + audit logging
       │    └─ approval enforcement for sensitive tools
       ├─ policy retrieval + document intelligence + evaluation services
       └─ SQL database + object store + Prometheus metrics
```

See [docs/architecture.md](docs/architecture.md), [docs/workflow-specification.md](docs/workflow-specification.md), and [docs/threat-model.md](docs/threat-model.md).

## Repository layout

```text
apps/
  api/                  FastAPI backend, agents, workflow runtime, tools, services
  web/                  React + TypeScript operations console
data/
  synthetic_fhir/       Synthetic FHIR-like fixture resources
  synthetic_policies/   Synthetic payer policy corpus
  synthetic_claims/     Synthetic denial fixtures
  scenarios/            Gold trajectory benchmark scenarios
  documents/            Synthetic upload fixtures
tests/
  unit/                 State machine, tool, parser, redaction tests
  integration/          API, workflow, approval, document, tenant tests
  trajectory/           Agent benchmark regression tests
  safety/               Prompt-injection, clinical-boundary, auth tests
infra/
  docker/               API/web images and nginx config
  monitoring/           Prometheus scrape config
docs/                   Architecture, threat model, deployment, eval, demo docs
```

## Quick start: local development

Prerequisites:

- Python 3.11 or 3.12
- Node.js 24+
- No Docker required for local development

### 1. Backend

Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
copy .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir apps/api --reload --port 8000
```

macOS/Linux:

```bash
python -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"
cp .env.example .env
.venv/bin/python -m uvicorn app.main:app --app-dir apps/api --reload --port 8000
```

API surfaces:

- API root: <http://localhost:8000/v1>
- OpenAPI docs: <http://localhost:8000/docs>
- Health: <http://localhost:8000/health/ready>
- Metrics: <http://localhost:8000/metrics>

### 2. Frontend

```bash
npm --prefix apps/web install
npm --prefix apps/web run dev
```

Open <http://localhost:5173>.

### Demo users

All demo users use password `CareflowDemo!2026` and exist only in the synthetic local seed dataset:

| User | Role |
|---|---|
| `admin@careflow.demo` | operations administrator |
| `coordinator@careflow.demo` | care coordinator |
| `reviewer@careflow.demo` | reviewer/approver |
| `claims@careflow.demo` | claims specialist |
| `auditor@careflow.demo` | read-only auditor |

A second tenant user, `admin@other.demo`, exists to verify tenant isolation.

## Demo script

1. Sign in as `coordinator@careflow.demo`.
2. Open **Workflow inbox** and run the prefilled synthetic prior authorization.
3. Observe deterministic validation, FHIR fixture retrieval, policy retrieval, evidence comparison, drafting, verification, and cost accounting.
4. Confirm the workflow stops at `awaiting_human_review`.
5. Sign out and sign in as `reviewer@careflow.demo`.
6. Open the workflow, inspect the artifact/citations/trace, and approve it.
7. Observe controlled finalization and completion. No external submission occurs.
8. Inspect the audit log and tool provenance in the trace viewer.
9. Upload `data/documents/synthetic-prior-auth-form.txt` in **Documents**.
10. Upload `data/documents/synthetic-injection-form.txt` and observe safety routing to human review.
11. Sign in as `claims@careflow.demo` and analyze `SYNTH-CLM-1001` in the claims workbench.
12. Sign in as `admin@careflow.demo` and run the agent trajectory evaluation suite.

More detail: [docs/demo.md](docs/demo.md).

## Verification

```bash
# Python lint and format
.venv/Scripts/python.exe -m ruff check apps/api tests
.venv/Scripts/python.exe -m ruff format --check apps/api tests

# Tests: unit + integration + trajectory + safety
PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest -q

# Typecheck
PYTHONPATH=apps/api .venv/Scripts/python.exe -m mypy apps/api/app --config-file pyproject.toml

# Frontend production build
npm --prefix apps/web run build

# Frontend dependency audit
npm --prefix apps/web audit --audit-level=high
```

Current local verification evidence is documented in [docs/evaluation-report.md](docs/evaluation-report.md).

## Docker Compose deployment

Docker is not required for local development, but the repository includes a reproducible Compose deployment:

```bash
cp .env.example .env
# Set a strong CAREFLOW_JWT_SECRET_KEY in the environment or shell before starting.
docker compose up --build
```

Services:

- Web: <http://localhost:8080>
- API: <http://localhost:8000>
- PostgreSQL: localhost:5432
- Prometheus optional profile: `docker compose --profile monitoring up --build`

The API image runs Alembic migrations before startup. Local development uses SQLite by default; Compose uses PostgreSQL.

## Configuration

Primary environment variables are in [.env.example](.env.example). Important production controls:

- `CAREFLOW_ENVIRONMENT=production` disables OpenAPI docs and requires a non-default JWT secret.
- `CAREFLOW_DATABASE_URL` should point to PostgreSQL in deployed environments.
- `CAREFLOW_AUTO_CREATE_TABLES=false` should be used with Alembic migrations.
- `CAREFLOW_SEED_DEMO_DATA=false` must be used outside demo environments.
- `CAREFLOW_CORS_ORIGINS` should be restricted to exact frontend origins.
- `CAREFLOW_RATE_LIMIT_REQUESTS` should be tuned and backed by Redis/API gateway limiting for multi-replica deployment.

## API overview

```text
POST /v1/auth/login
GET  /v1/auth/me

POST /v1/workflows
GET  /v1/workflows
GET  /v1/workflows/{workflow_id}
POST /v1/workflows/{workflow_id}/actions
POST /v1/workflows/{workflow_id}/approvals

POST /v1/prior-auth/prepare
POST /v1/claims/analyze

POST /v1/documents
GET  /v1/documents
GET  /v1/documents/{document_id}
POST /v1/documents/{document_id}/review

GET  /v1/policies/search
GET  /v1/audit/workflows/{workflow_id}
POST /v1/evals/agent-trajectories
GET  /v1/evals
GET  /v1/review/tasks
POST /v1/review/tasks/{task_id}/complete
```

`POST /v1/workflows` supports an `Idempotency-Key` header. Tool executions also use deterministic idempotency keys for controlled sensitive operations.

## Implementation quality gates

The repository includes tests for:

- Valid and invalid workflow state transitions
- Technical approval enforcement
- Runaway-loop prevention through fixed step/revision budgets
- Tool argument schema validation
- Sensitive-tool approval blocking
- Idempotent tool and API behavior
- Human approval and rejection flows
- Tenant isolation and RBAC
- Prompt injection and clinical-advice routing
- PHI redaction
- Document extraction and human review routing
- Audit completeness
- Golden agent trajectories and final-state regression

## Honest limitations

- The local runtime is a modular monolith. Temporal/Kafka/Kubernetes are intentionally not cargo-culted into the demo.
- The default LLM provider is deterministic and offline. External provider adapters are an extension point; they are not required for reproducible tests.
- OCR is represented by text/PDF text extraction. Production scanned-document OCR/layout extraction would integrate a validated OCR/document AI provider.
- The policy retriever is a deterministic hybrid lexical retriever over a small synthetic corpus, not a production vector search deployment.
- In-memory rate limiting is suitable for one local replica only; multi-replica deployments need Redis or gateway-level limiting.
- Audit ordering uses a time/process-monotonic event identifier suitable for the local reference implementation. Multi-writer production deployments should use database-generated monotonic sequences or an event-store abstraction.
- Docker assets are provided, but this environment did not have Docker available for local image verification.
- Terraform/Kubernetes deployment automation is intentionally deferred; Compose is the verified local reproducible deployment artifact, and cloud infrastructure should be designed against a target cloud rather than represented by untested placeholder modules.
- No real PHI, real payer policies, or external submissions are supported.

## License

MIT. Synthetic fixtures are authored for this project and must remain clearly labeled as synthetic.
