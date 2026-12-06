# ADR 0003: Offline deterministic LLM provider as the default

## Status

Accepted

## Context

A portfolio/reference implementation must be reproducible without secrets, network access, or variable vendor behavior. Healthcare workflow artifacts also need strict grounding in verified facts.

## Decision

Use a deterministic offline provider by default. It renders only caller-supplied facts, evidence citations, and explicit human-review boundaries. External LLM providers are an adapter-level extension rather than a test dependency.

## Consequences

Positive:

- CI and demos are deterministic.
- Evaluation measures orchestration and control quality rather than vendor variability.
- Cost/token instrumentation can still be demonstrated.
- No secrets are required locally.

Negative:

- Generated artifact quality is template-like.
- Does not prove external model behavior.
- Provider adapters and model-specific evaluations must be added before real deployment.

## Alternatives considered

- OpenAI/Anthropic default: rejected for reproducibility and secret management.
- No generation at all: rejected because grounded drafting and cost/abstraction boundaries are part of the engineering demonstration.
