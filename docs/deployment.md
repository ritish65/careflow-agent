# Deployment guide

## Local SQLite deployment

Use local SQLite only for development and evaluation:

```bash
cp .env.example .env
python -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m uvicorn app.main:app --app-dir apps/api --host 0.0.0.0 --port 8000
```

Windows paths are documented in the root README.

## Docker Compose

```bash
export CAREFLOW_JWT_SECRET_KEY='replace-with-a-long-random-secret'
docker compose up --build
```

The Compose API command runs:

```bash
python -m alembic upgrade head
python -m uvicorn app.main:app --app-dir apps/api --host 0.0.0.0 --port 8000
```

Compose is suitable for reproducible synthetic demos and integration environments. It is not by itself a hardened production architecture.

## Database migrations

Generate a migration after model changes:

```bash
CAREFLOW_DATABASE_URL=sqlite:///./var/migration.db \
PYTHONPATH=apps/api \
python -m alembic revision --autogenerate -m 'describe change'
```

Apply migrations:

```bash
PYTHONPATH=apps/api python -m alembic upgrade head
```

Production startup should use `CAREFLOW_AUTO_CREATE_TABLES=false` and require migrations to be applied through deployment automation.

## Production configuration checklist

- [ ] `CAREFLOW_ENVIRONMENT=production`
- [ ] Strong random `CAREFLOW_JWT_SECRET_KEY` or migration to enterprise OIDC signing keys
- [ ] `CAREFLOW_SEED_DEMO_DATA=false`
- [ ] `CAREFLOW_AUTO_CREATE_TABLES=false`
- [ ] Managed PostgreSQL with backup, encryption, private networking, and least-privilege user
- [ ] Exact CORS origins
- [ ] Cloud object storage with access logging and retention policy
- [ ] Distributed rate limiting through Redis or API gateway
- [ ] Central structured log shipping and metrics scraping
- [ ] Secrets manager; no secrets in environment files or images
- [ ] Container image scanning and dependency scanning
- [ ] Backup/restore test evidence
- [ ] Incident response and audit review process

## Observability

Metrics exposed at `/metrics` include:

- HTTP request count/latency
- workflow transition count by type/source/target
- tool call count and duration
- estimated model cost by agent/model
- workflow event count

Production deployments should additionally emit traces across API → orchestrator → tool gateway → database using OpenTelemetry and propagate workflow/request identifiers.

## Backup and recovery

The reference implementation stores critical state in PostgreSQL and object storage. A real deployment should:

1. Enable managed database point-in-time recovery.
2. Version or replicate object storage according to retention requirements.
3. Test restoration into an isolated environment.
4. Verify that workflow state, audit events, documents, approvals, and idempotency records restore consistently.
5. Document RTO/RPO and owner.

## Scaling guidance

Do not scale by adding agents first. Measure:

- API p95/p99 latency
- workflow-step latency
- database query time
- document extraction duration
- review queue wait time
- failure/retry rates
- cost per completed workflow

Then scale the bottleneck. Likely first evolutions are background workflow workers and a separate document-processing worker.
