# Workflow specification

## Scope

Implemented workflow types:

- `prior_authorization`
- `claim_denial_analysis`

Document intelligence is implemented as a pipeline and review queue. It can be linked into future workflow types without changing the tool gateway or audit contracts.

## Canonical state machine

```text
created
→ validating_inputs
→ retrieving_policy
→ gathering_evidence
→ drafting
→ verifying
→ awaiting_human_review
→ approved
→ executing
→ monitoring
→ completed
```

Failure and recovery states:

```text
validation_failed
retrieval_failed
verification_failed
rejected_by_human
execution_failed
cancelled
escalated
```

Transitions are defined in `app/workflow/states.py` and validated centrally. Invalid jumps such as `created → completed` are rejected.

## Approval invariant

The transition validator refuses movement into `approved` or `executing` unless workflow state records `approval.status == "approved"`. This is a technical invariant, not a prompt instruction.

Sensitive tool calls such as `finalize_operational_artifact` additionally require tool-gateway context `approval_status == "approved"`. This creates defense in depth:

1. State machine blocks invalid transitions.
2. Tool gateway blocks sensitive execution without approval.
3. RBAC restricts who can record approval decisions.
4. Requester self-approval is denied unless acting as operations administrator.
5. Every decision is audit logged.

## Prior-authorization workflow

Required inputs:

- `patient_ref`
- `procedure_code`
- `payer_id`
- `service_description`

Optional inputs:

- `clinical_notes`
- `document_id`

Execution sequence:

1. Validate required fields deterministically.
2. Verify synthetic FHIR patient fixture.
3. Verify active synthetic coverage.
4. Retrieve synthetic payer policy criteria.
5. Extract structured policy requirements.
6. Gather conditions, encounter, and medication fixtures.
7. Compare requirements against evidence.
8. Compute follow-up deadline deterministically.
9. Render grounded preparation packet.
10. Verify citations, required facts, and human-review boundary.
11. Create pending approval and stop.
12. On approval, finalize controlled artifact marker and create follow-up task.
13. Complete after monitoring checkpoint.

No payer submission occurs.

## Claim-denial workflow

Required input:

- `claim_number`

Execution sequence:

1. Validate input.
2. Retrieve synthetic claim fixture.
3. Normalize denial code through deterministic mapping.
4. Retrieve denial-management policy.
5. Compare claim documentation against structured requirements.
6. Draft correction checklist or appeal-preparation artifact.
7. Verify citations and claim facts.
8. Stop for human review.
9. Finalize only after approval.

No appeal is filed externally.

## Retry, recovery, and cancellation

- Updated workflow inputs are rescanned by the safety/compliance router before validation or tool execution resumes.

- Workflow state is persisted after each state transition.
- `resume` continues active workflows after restart.
- `retry` maps failed states to their valid retry states.
- `update_inputs` permits correction of validation failures and revalidates.
- `revise` moves a human-rejected artifact back to drafting.
- Fixed workflow step and revision budgets prevent unbounded loops.
- Cancellation transitions to `cancelled` where valid and compensates open workflow tasks by marking them cancelled.

## Idempotency

- API workflow creation accepts `Idempotency-Key`.
- Controlled finalization and follow-up task creation use deterministic keys.
- Tool gateway keys include tool name, arguments, workflow, and tenant context.
- Document pipeline keys are versioned so extraction logic changes do not replay stale outputs.

## Audit events

Required event classes:

- `workflow_created`
- `workflow_inputs_updated`
- `agent_step`
- `tool_call`
- `state_transition`
- `approval_decision`
- `controlled_execution_completed`
- `compensation_action`
- document upload/review events

Tool events include sanitized inputs/outputs, provenance, sensitivity, and idempotency key.
