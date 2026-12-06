# Data governance and synthetic fixtures

## Data inventory

| Dataset | Location | Source | Status |
|---|---|---|---|
| Synthetic patient/coverage/encounter/conditions/medications | `data/synthetic_fhir/` | Authored FHIR R4-like fixtures | Synthetic |
| Synthetic payer policies | `data/synthetic_policies/policies.json` | Authored for this project | Synthetic; not real payer policy |
| Synthetic claims/denials | `data/synthetic_claims/claims.json` | Authored for this project | Synthetic |
| Synthetic documents | `data/documents/` | Authored for this project | Synthetic |
| Agent scenarios | `data/scenarios/agent_trajectories.json` | Authored expected trajectories | Synthetic |

## Rules

1. Never commit real PHI or real patient documents.
2. Every fixture must be clearly labeled synthetic.
3. Public screenshots/videos must use only fixture records.
4. Policy fixtures must not be represented as real payer policy.
5. If external licensed datasets are added, document source, license, transformation, and redistribution terms.
6. MIMIC or credentialed datasets must not be committed or required for reproducibility.

## PHI redaction

The document pipeline applies regex-based redaction for common SSN, email, phone, and MRN patterns before persisting extracted text. Audit sanitization truncates/redacts large free-text fields. This is defense in depth, not proof that all PHI is detected.

## Retention and deletion

The local reference implementation does not implement automated retention/deletion. A production implementation should define:

- Document/object retention period.
- Audit retention period and legal hold behavior.
- Workflow archival policy.
- Tenant deletion/export workflow.
- Backup encryption and restore deletion propagation.
- Data-processing inventory and region controls.

## Synthetic demo identities

Demo login credentials exist only for local evaluation and must not be enabled outside development/demo environments. Set `CAREFLOW_SEED_DEMO_DATA=false` in staging/production.
