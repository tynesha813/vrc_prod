# Proposed finding severity rubric v1
Independent of existing urgent/review/informational signal engine.
- Critical: credible catastrophic exposure to restricted assets or critical operations with a viable compromise path and insufficient mitigation.
- High: material control failure and significant exposure with insufficient mitigation.
- Medium: constrained exposure or effective partial mitigation.
- Low: isolated weakness with limited security impact.
- Informational: improvement opportunity without demonstrated deficiency.
Assess asset sensitivity, access privilege, exploitability, business criticality, blast radius, dependencies and verified compensating controls. Record rationale and evidence confidence separately. Missing evidence is not proof of failure. Unknown context requires human review rather than invented facts. Critical and high findings require human escalation; suspected compromise requires immediate triage. No automated risk acceptance.
Coverage: covered = explicit evidence adequate for the control and evidence scope; partial = some evidence but material limitations or exceptions; not_covered = no adequate evidence (distinguish missing evidence from confirmed failure); not_applicable = justified by trusted supplier context.
These are proposed policy criteria requiring assessor approval, not Anthropic policy.

## Calibrated override
Privileged production access without enforced MFA, with access to sensitive data and no validated effective compensating controls, is Critical and requires immediate human escalation. This is a VRC-specific risk tolerance rule.
