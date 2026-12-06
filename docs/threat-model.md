# Threat model

## Assets

- Synthetic workflow state and artifacts
- Tenant identity and role assignments
- Audit events and provenance
- Object-store documents
- Policy and claim fixtures
- API credentials/signing keys
- Availability of workflow and document processing services

Although repository fixtures are synthetic, the controls are designed as if users may paste sensitive operational information.

## Actors

- External unauthenticated attacker
- Authenticated low-privilege user
- Malicious or compromised tenant user
- Malicious document/upload content
- Prompt-injection content embedded in free text or documents
- Compromised dependency or supply-chain artifact
- Curious reviewer/auditor attempting cross-tenant access

## Security controls implemented

### Identity and access

- JWT bearer authentication with expiration and issuer validation.
- PBKDF2-HMAC password hashing for local demo users.
- Role-based authorization on routes and tool invocations.
- Tenant-scoped database queries.
- Requester self-approval restriction.
- Production startup rejects default JWT secret.

### Workflow and agent safety

- Explicit state machine rejects invalid transitions.
- Approval status is technically required for restricted transitions.
- Sensitive tool gateway methods require approved context.
- Fixed workflow step budget and revision budget prevent unbounded loops.
- Prompt-injection and clinical-advice detection escalates before tool execution, including when workflow inputs are updated during retry/recovery.
- Deterministic tools are authoritative for facts and transactions.

### Input and document handling

- Pydantic request/tool validation.
- Upload extension/content-type/size validation.
- Executable magic-byte rejection.
- PDF text extraction errors handled without executing file content.
- PHI redaction before extracted text persistence.
- Prompt-injection findings route documents to human review.
- Filenames sanitized before object storage.

### Audit and integrity

- Ordered audit events for workflow, agent, tool, approval, review, and compensation actions.
- Tool inputs/outputs are sanitized/truncated and include provenance.
- Idempotency records prevent duplicate controlled actions.
- Security headers and CORS restrictions.
- Rate limiting for local single-replica deployment.

## Main threats and mitigations

| Threat | Mitigation | Residual risk |
|---|---|---|
| Approval bypass through crafted state transition | Central transition validator + sensitive tool approval check + integration tests | Low in reference implementation |
| Cross-tenant data access | Tenant-scoped queries + integration tests | Must be revalidated when queries/services change |
| Prompt injection through notes/documents | Pre-tool safety scan, document review routing, deterministic tools, no secret-bearing prompts | Pattern-based detection is not complete; use dedicated injection evaluation and content isolation in production |
| PHI leakage in logs/audit | Redaction/truncation/hash previews in audit sanitizer | Regex redaction is imperfect; production needs validated PHI detection and DLP controls |
| Malicious file upload | Size/type/extension/magic validation, no execution, isolated storage | No malware scanner or OCR sandbox locally; integrate scanning sandbox in production |
| Idempotent replay confusion after logic change | Versioned document idempotency keys | Broader tool-version compatibility policy needed for long-lived production workflows |
| Brute-force login | Rate limiting and hashed passwords | Local demo lacks MFA/OIDC lockout; use enterprise IdP in production |
| Dependency vulnerabilities | Locked npm dependencies, CI audits, version constraints | Python lock/audit should run continuously in CI and deployment scanning |
| Unauthorized model autonomy | Fixed budgets, explicit states, deterministic facts, human approval | External LLM provider quality/prompt hardening still required |

## Production gaps requiring organizational controls

Do not interpret this project as HIPAA compliance. A real deployment requires at minimum:

- Enterprise OIDC/SAML, MFA, joiner/mover/leaver process, least privilege.
- Cloud KMS, secrets manager, encryption-at-rest/in-transit verification.
- Network segmentation, private database/object endpoints, WAF/API gateway.
- Centralized immutable audit log shipping and retention.
- Backup/restore testing, disaster-recovery objectives, incident response.
- Malware scanning and sandboxed document processing.
- Formal HIPAA risk analysis, business associate agreements, policies, training, and compliance operations.
- Clinical/product governance and validated customer-specific workflow configuration.
- Penetration testing and dependency/container/image scanning.
- Data-processing inventory, retention/deletion implementation, and tenant deletion workflows.

## Abuse cases explicitly out of scope

- Autonomous diagnosis, prescribing, or emergency triage.
- External payer submission without customer-approved integration and human controls.
- Bulk exfiltration or scraping of patient records.
- Use of real patient data in public portfolio artifacts.
