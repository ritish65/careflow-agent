# Operations runbook

## Health checks

- Liveness: `/health/live`
- Readiness: `/health/ready` verifies database connectivity
- Metrics: `/metrics`

## Common operational scenarios

### Workflow appears stuck

1. Fetch workflow state.
2. Inspect `status`, `errors`, `missing_fields`, and latest audit events.
3. If in a failure state, use `retry` only after correcting the cause.
4. If awaiting review, do not force completion; route to reviewer.
5. If validation failed, use `update_inputs` with corrected data.

### Tool failures increase

1. Check `careflow_tool_calls_total{status="error"}` and duration histograms.
2. Inspect audit tool events for inputs, outputs, and provenance.
3. Verify fixture/database availability.
4. Check schema mismatch after deployments.

### Review queue backlog grows

1. Count open tasks by assigned role.
2. Measure review wait time.
3. Check document confidence distribution and injection finding volume.
4. Tune extraction or routing only with evaluation evidence; do not auto-approve low-confidence items.

### Approval bypass concern

1. Query audit for `approval_decision` and `state_transition` ordering.
2. Verify every `executing` transition is preceded by approved status.
3. Verify sensitive tool events have approval context.
4. Run approval regression tests before deploying changes.

### Database restore validation

1. Restore into isolated environment.
2. Verify counts for workflows, approvals, audit events, documents, tasks, idempotency keys.
3. Resume one non-terminal synthetic workflow.
4. Verify object-store references resolve.
5. Record restore evidence and timing.

## Safe operational rules

- Never manually mutate workflow state to completed.
- Never delete audit events as a routine operational action.
- Never upload real PHI to the demo environment.
- Never bypass human review because a demo is running slowly.
- Treat unexpected safety escalations as correct-by-default until triaged.
