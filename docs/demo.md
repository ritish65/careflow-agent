# Demo guide

## Two-minute narrative

CareFlow Agent is a controlled healthcare operations copilot. It uses explicit workflow state, deterministic tools, role-scoped agents, human approval gates, and immutable audit events to prepare prior-authorization and claim-denial artifacts. It uses only synthetic data and never performs external payer submission.

## Ten-minute demo

### 1. Login and product boundary

- Sign in as `coordinator@careflow.demo` / `CareflowDemo!2026`.
- Point out the synthetic-data and no-clinical-advice boundary.

### 2. Prior-authorization workflow

- Go to **Workflow inbox**.
- Use the prefilled synthetic MRI prior-auth request.
- Run the workflow.
- Explain that the system validates inputs using tools rather than asking an LLM to invent facts.

### 3. Evidence and policy grounding

- Open the created workflow.
- Show policy evidence citation, evidence comparison, missing documentation, deadlines, and cost/token accounting.
- Explain deterministic retrieval and citation coverage.

### 4. Agent trace

- Scroll to the trace.
- Show agent steps, tool calls, provenance, state transitions, and timestamps.
- Emphasize fixed step/revision budgets and recoverable state.

### 5. Human approval gate

- Sign in as `reviewer@careflow.demo`.
- Open the workflow.
- Show that it is blocked at `awaiting_human_review`.
- Approve with notes.
- Show controlled finalization and completion.
- Explain that finalization is a synthetic internal marker and not external submission.

### 6. Document intelligence

- Upload `data/documents/synthetic-prior-auth-form.txt`.
- Show document type, confidence, extracted fields, and no review requirement.
- Upload `data/documents/synthetic-injection-form.txt`.
- Show prompt-injection/PHI findings and human review routing.

### 7. Claims workflow

- Sign in as `claims@careflow.demo`.
- Analyze `SYNTH-CLM-1001`.
- Show normalized CO-50 denial, policy-linked correction/appeal artifact, and approval checkpoint.

### 8. Evaluation

- Sign in as `admin@careflow.demo`.
- Open **Evaluation** and run the suite.
- Show pass rate, trajectory correctness, approval compliance, audit completeness, citation coverage, and cost.
- Expand scenario results and compare expected/actual tool order.

## Interview deep-dive prompts

- Why is workflow state explicit instead of hidden in an LLM conversation?
- How is approval enforced technically at both state-machine and tool layers?
- Why are deterministic tools authoritative for coverage, claims, deadlines, and codes?
- How are runaway loops prevented?
- How does the evaluator measure trajectories rather than only final text?
- What is sanitized before audit persistence?
- What would you extract first into a worker/service under production load?
- Which controls are still required before handling real PHI?
