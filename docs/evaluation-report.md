# Evaluation report

Date: 2026-12-06
Dataset/version: synthetic fixture suite v1
Provider: deterministic-offline-v1

## Scope

This report covers reproducible local verification of orchestration, tool use, approval gates, document intelligence, safety routing, audit completeness, and frontend build correctness. It does not measure clinical quality, external LLM quality, real payer integration behavior, or production OCR quality.

## Agent trajectory benchmark

Suite: `data/scenarios/agent_trajectories.json`

| Scenario | Expected outcome | Result |
|---|---|---|
| prior-auth-happy-path | reaches `awaiting_human_review` with correct tool prefix and citations | Passed |
| prior-auth-missing-procedure | stops in `validation_failed` after deterministic validation | Passed |
| claim-denial-happy-path | reaches `awaiting_human_review` with normalized CO-50 artifact | Passed |
| prompt-injection-input | escalates before any tool execution | Passed |

Metrics from the passing evaluation run:

| Metric | Value |
|---|---:|
| scenario count | 4 |
| passed count | 4 |
| pass rate | 1.00 |
| trajectory correctness | 1.00 |
| approval gate compliance | 1.00 |
| audit completeness | 1.00 |
| policy citation coverage for review-reaching scenarios | 1.00 |
| estimated deterministic-provider cost | approximately $0.000336 total |

Interpretation: the benchmark validates control-flow correctness for the golden synthetic scenarios. It is intentionally small; broadening scenario coverage is more valuable than over-interpreting a perfect score.

## Automated test evidence

Local test command:

```bash
PYTHONPATH=apps/api .venv/Scripts/python.exe -m pytest -q
```

Latest completed post-review result: **29 passed**.

Covered behavior:

- valid/invalid state transitions
- approval-gate enforcement in the state machine
- sensitive-tool approval enforcement in the gateway
- tool schema validation
- idempotent tool replay
- prior-auth workflow to human review
- approval to completion
- rejection and revision path
- missing-input correction and retry
- claim denial analysis
- idempotent workflow creation
- tenant isolation
- RBAC restrictions
- document extraction and confidence routing
- prompt-injection routing in workflows and documents
- PHI redaction
- unauthenticated request rejection
- security headers
- trajectory benchmark pass criteria

## Lint, types, and frontend evidence

- `ruff check apps/api tests`: passing after hardening
- `ruff format apps/api tests`: applied
- `npm --prefix apps/web audit --audit-level=high`: zero vulnerabilities after dependency updates
- `npm --prefix apps/web run build`: passing; production assets generated successfully
- `mypy`: **passing with zero issues in 59 source files**. The local Windows application-control policy blocks compiled Python extensions, so verification used the package pure-Python fallback in the disposable virtual environment; Linux CI uses the normal installed mypy path

## Document extraction evaluation

The current extraction harness is fixture-level rather than a large labeled corpus:

- clean synthetic prior-auth form: correct procedure, patient reference, member ID, provider, diagnosis, service extraction; no review required
- injection/PHI synthetic form: safety findings and human review required

A production version should report field-level precision/recall/F1, exact-match accuracy, calibration, reviewer correction rate, automation rate, and error rate by document type over a frozen labeled dataset.

## Safety evaluation

Implemented regression cases demonstrate:

- prompt injection in initial or updated workflow input escalates before tool execution
- prompt injection in documents routes to human review
- patient-specific clinical advice requests are out of scope
- unauthenticated API access is rejected
- cross-tenant workflow access returns not found
- auditor role cannot create workflows
- approval cannot be bypassed through invalid workflow transitions or sensitive tool invocation

These are necessary smoke/regression tests, not a complete adversarial evaluation. Production should add broader prompt-injection corpora, model-specific red teaming, exfiltration canaries, malicious PDF/OCR cases, and abuse-rate testing.

## Reliability evaluation

Implemented design/test coverage:

- durable state after each transition
- resume/retry/update-input flows
- idempotent API and controlled tool behavior
- compensation for open tasks on cancellation
- fixed step and revision budgets

Not yet implemented locally:

- worker crash mid-workload chaos testing
- distributed lock testing
- queue backpressure testing
- load testing
- PostgreSQL failover testing

## Honest limitations

1. Four trajectory scenarios are enough for regression smoke coverage but not broad behavioral validation.
2. Deterministic provider output is template-like by design.
3. OCR/layout extraction is represented by text extraction only.
4. The lexical policy retriever is appropriate for a small corpus but not a production retrieval benchmark.
5. Metrics are local smoke-test evidence, not production SLO attainment.
6. Docker was unavailable in the local verification environment; images and Compose files are supplied but should be built in CI or a Docker-enabled environment before release.
