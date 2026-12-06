from enum import StrEnum


class WorkflowStatus(StrEnum):
    CREATED = "created"
    VALIDATING_INPUTS = "validating_inputs"
    RETRIEVING_POLICY = "retrieving_policy"
    GATHERING_EVIDENCE = "gathering_evidence"
    DRAFTING = "drafting"
    VERIFYING = "verifying"
    AWAITING_HUMAN_REVIEW = "awaiting_human_review"
    APPROVED = "approved"
    EXECUTING = "executing"
    MONITORING = "monitoring"
    COMPLETED = "completed"
    VALIDATION_FAILED = "validation_failed"
    RETRIEVAL_FAILED = "retrieval_failed"
    VERIFICATION_FAILED = "verification_failed"
    REJECTED_BY_HUMAN = "rejected_by_human"
    EXECUTION_FAILED = "execution_failed"
    CANCELLED = "cancelled"
    ESCALATED = "escalated"


TERMINAL_STATUSES = {WorkflowStatus.COMPLETED, WorkflowStatus.CANCELLED}
BLOCKED_STATUSES = {
    WorkflowStatus.AWAITING_HUMAN_REVIEW,
    WorkflowStatus.VALIDATION_FAILED,
    WorkflowStatus.RETRIEVAL_FAILED,
    WorkflowStatus.VERIFICATION_FAILED,
    WorkflowStatus.REJECTED_BY_HUMAN,
    WorkflowStatus.EXECUTION_FAILED,
    WorkflowStatus.ESCALATED,
}

ALLOWED_TRANSITIONS: dict[WorkflowStatus, set[WorkflowStatus]] = {
    WorkflowStatus.CREATED: {
        WorkflowStatus.VALIDATING_INPUTS,
        WorkflowStatus.CANCELLED,
        WorkflowStatus.ESCALATED,
    },
    WorkflowStatus.VALIDATING_INPUTS: {
        WorkflowStatus.RETRIEVING_POLICY,
        WorkflowStatus.VALIDATION_FAILED,
        WorkflowStatus.ESCALATED,
        WorkflowStatus.CANCELLED,
    },
    WorkflowStatus.RETRIEVING_POLICY: {
        WorkflowStatus.GATHERING_EVIDENCE,
        WorkflowStatus.RETRIEVAL_FAILED,
        WorkflowStatus.ESCALATED,
        WorkflowStatus.CANCELLED,
    },
    WorkflowStatus.GATHERING_EVIDENCE: {
        WorkflowStatus.DRAFTING,
        WorkflowStatus.VALIDATION_FAILED,
        WorkflowStatus.ESCALATED,
        WorkflowStatus.CANCELLED,
    },
    WorkflowStatus.DRAFTING: {
        WorkflowStatus.VERIFYING,
        WorkflowStatus.VALIDATION_FAILED,
        WorkflowStatus.CANCELLED,
    },
    WorkflowStatus.VERIFYING: {
        WorkflowStatus.AWAITING_HUMAN_REVIEW,
        WorkflowStatus.VERIFICATION_FAILED,
        WorkflowStatus.DRAFTING,
        WorkflowStatus.ESCALATED,
    },
    WorkflowStatus.AWAITING_HUMAN_REVIEW: {
        WorkflowStatus.APPROVED,
        WorkflowStatus.REJECTED_BY_HUMAN,
        WorkflowStatus.CANCELLED,
        WorkflowStatus.ESCALATED,
    },
    WorkflowStatus.APPROVED: {WorkflowStatus.EXECUTING, WorkflowStatus.CANCELLED},
    WorkflowStatus.EXECUTING: {
        WorkflowStatus.MONITORING,
        WorkflowStatus.EXECUTION_FAILED,
        WorkflowStatus.CANCELLED,
    },
    WorkflowStatus.MONITORING: {
        WorkflowStatus.COMPLETED,
        WorkflowStatus.ESCALATED,
        WorkflowStatus.EXECUTION_FAILED,
    },
    WorkflowStatus.VALIDATION_FAILED: {
        WorkflowStatus.VALIDATING_INPUTS,
        WorkflowStatus.ESCALATED,
        WorkflowStatus.CANCELLED,
    },
    WorkflowStatus.RETRIEVAL_FAILED: {
        WorkflowStatus.RETRIEVING_POLICY,
        WorkflowStatus.ESCALATED,
        WorkflowStatus.CANCELLED,
    },
    WorkflowStatus.VERIFICATION_FAILED: {
        WorkflowStatus.DRAFTING,
        WorkflowStatus.ESCALATED,
        WorkflowStatus.CANCELLED,
    },
    WorkflowStatus.REJECTED_BY_HUMAN: {WorkflowStatus.DRAFTING, WorkflowStatus.CANCELLED},
    WorkflowStatus.EXECUTION_FAILED: {
        WorkflowStatus.EXECUTING,
        WorkflowStatus.ESCALATED,
        WorkflowStatus.CANCELLED,
    },
    WorkflowStatus.ESCALATED: {WorkflowStatus.VALIDATING_INPUTS, WorkflowStatus.CANCELLED},
    WorkflowStatus.COMPLETED: set(),
    WorkflowStatus.CANCELLED: set(),
}
