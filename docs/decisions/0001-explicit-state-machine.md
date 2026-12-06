# ADR 0001: Explicit workflow state machine instead of free-running agents

## Status

Accepted

## Context

Healthcare operations workflows are long-running, auditable, and high-impact. A free-running LLM loop makes state difficult to recover, test, approve, and explain. CareFlow must demonstrate enterprise control rather than maximal autonomy.

## Decision

Use a central explicit state machine with typed workflow state, valid transition maps, fixed step/revision budgets, and a durable orchestrator. Role agents execute only when the orchestrator enters their corresponding state.

## Consequences

Positive:

- Invalid transitions and approval bypasses can be tested centrally.
- Workflows can be resumed after restart.
- Agent trajectories can be compared against gold sequences.
- Human approval is a technical invariant.
- Interviewers can inspect the control plane independently of model behavior.

Negative:

- More upfront engineering than a simple agent loop.
- Adding workflows requires explicit state/transition design.
- Some flexible agent behavior is intentionally constrained.

## Alternatives considered

- LangGraph-only dynamic graph: useful, but graph execution alone does not provide approval/inventory/audit invariants; concepts can be integrated later without changing state contracts.
- Temporal-first implementation: production-attractive but too heavy for initial reproducible local demo. The orchestrator boundary keeps a migration path open.
- Chat-history state: rejected because recovery, auditability, and evaluation are weak.
