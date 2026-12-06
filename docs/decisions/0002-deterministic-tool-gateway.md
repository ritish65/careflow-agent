# ADR 0002: Deterministic tool gateway for facts and controlled actions

## Status

Accepted

## Context

LLMs can generate plausible but incorrect operational facts. Patient identity, coverage, claim status, policy requirements, deadlines, and submission state must come from systems of record. Tool use also needs authorization, schema validation, auditability, and idempotency.

## Decision

Route all operational facts and controlled actions through a central tool gateway. Tools are deterministic in the local implementation, schema-validated at input/output boundaries, role-authorized, audit logged, provenance tagged, and idempotent where needed.

## Consequences

Positive:

- Reduces hallucination surface.
- Enables golden trajectory evaluation.
- Creates a single enforcement point for approval and tenant boundaries.
- Makes external system integration replaceable behind stable contracts.

Negative:

- Tool contracts require maintenance.
- Deterministic local implementations are simplified compared with real FHIR/payer systems.
- Gateway complexity is deliberately higher than direct function calls.

## Alternatives considered

- Direct agent-to-service calls: rejected because enforcement becomes inconsistent.
- MCP-only dynamic tool invocation: promising integration pattern, but local explicit contracts are easier to test and reason about; an MCP adapter can be added.
