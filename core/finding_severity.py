"""Deterministic document risk policy; inputs are validated assessor facts, not raw LLM claims."""
from dataclasses import dataclass, fields
from typing import Optional

POLICY_VERSION = "2.0-draft"
LEVELS = ("low", "medium", "high", "critical")

@dataclass(frozen=True)
class RiskInput:
    supplier_criticality: str
    data_sensitivity: str
    control_design: str = "unknown"
    operating_effectiveness: str = "unknown"
    evidence_sufficiency: str = "insufficient"
    exposure: str = "unknown"
    access_privileges: str = "unknown"
    compensating_controls: str = "unknown"
    remediation: str = "unknown"
    finding_present: Optional[bool] = None
    unauthorized_ai_training: bool = False
    cross_tenant_exposure: bool = False
    privileged_production_mfa_gap: bool = False
    external_vulnerability_severity: Optional[str] = None
    missing_response_or_recovery: bool = False
    suspected_prompt_injection: bool = False
    suspected_unauthorized_disclosure: bool = False
    retention_deletion_gap: bool = False
    personal_data: Optional[bool] = None

    def __post_init__(self):
        allowed = {
            "supplier_criticality": ("high","medium","low"),
            "data_sensitivity": ("high","medium","low","none"),
            "control_design": ("adequate","inadequate","unknown"),
            "operating_effectiveness": ("effective","partial","ineffective","unknown"),
            "evidence_sufficiency": ("sufficient","insufficient","conflicting"),
            "exposure": ("external","internal","isolated","unknown"),
            "access_privileges": ("privileged","standard","none","unknown"),
            "compensating_controls": ("validated","unvalidated","absent","unknown"),
            "remediation": ("verified","planned","pending","unknown"),
            "external_vulnerability_severity": (None,*LEVELS),
        }
        for name, values in allowed.items():
            if getattr(self,name) not in values:
                raise ValueError("Invalid "+name)
        for name in ("finding_present","personal_data"):
            if getattr(self,name) is not None and type(getattr(self,name)) is not bool:
                raise ValueError("Invalid "+name)
        for name in ("unauthorized_ai_training","cross_tenant_exposure","privileged_production_mfa_gap","missing_response_or_recovery","suspected_prompt_injection","suspected_unauthorized_disclosure","retention_deletion_gap"):
            if type(getattr(self,name)) is not bool:
                raise ValueError("Invalid "+name)

def assess_risk(x: RiskInput) -> dict:
    """Conservative draft thresholds; never infer a finding from missing evidence."""
    rules, routes, reasons = [], set(), []
    impact = max({"low":0,"medium":1,"high":2}[x.supplier_criticality],
                 {"none":0,"low":0,"medium":1,"high":2}[x.data_sensitivity])
    confirmed = (x.finding_present is True or x.unauthorized_ai_training or
                 x.cross_tenant_exposure or x.privileged_production_mfa_gap or
                 x.external_vulnerability_severity is not None or
                 x.missing_response_or_recovery or x.retention_deletion_gap)
    effective = (x.control_design == "adequate" and x.operating_effectiveness == "effective"
                 and x.evidence_sufficiency == "sufficient" and x.finding_present is False
                 and not confirmed)
    coverage = "covered" if effective else "not_covered"
    if not confirmed and not effective and x.evidence_sufficiency != "sufficient":
        coverage = "unknown"
    elif x.operating_effectiveness == "partial" and not effective:
        coverage = "partial"
    severity = None
    if confirmed:
        severity = max(1,impact) if x.operating_effectiveness != "effective" else max(0,impact)
        if x.exposure == "external" and x.operating_effectiveness == "ineffective":
            severity = max(severity,2)
    def trigger(rule, floor, reason, route="Security"):
        nonlocal severity
        rules.append(rule); routes.add(route); reasons.append(reason)
        if floor is not None:
            severity = max(severity if severity is not None else 0,floor)
    if x.unauthorized_ai_training:
        trigger("R03",3,"Unauthorized training on restricted customer data","Privacy")
        routes.add("Legal")
    if x.cross_tenant_exposure:
        trigger("R04",3,"Confirmed cross-tenant exposure")
    if x.privileged_production_mfa_gap and x.compensating_controls != "validated":
        trigger("R05",3 if x.data_sensitivity=="high" else 2,"Privileged production MFA gap without validated protection")
    if x.external_vulnerability_severity in ("high","critical"):
        trigger("R06",LEVELS.index(x.external_vulnerability_severity),"Externally exploitable material vulnerability")
    if x.missing_response_or_recovery and x.supplier_criticality=="high":
        trigger("R07",2,"Critical supplier lacks response or recovery capability")
    if x.suspected_prompt_injection or x.suspected_unauthorized_disclosure:
        trigger("R08",None,"Suspected security event; quarantine for review")
    if x.retention_deletion_gap and x.personal_data is True:
        trigger("R09",None,"Personal data retention/deletion deficiency","Privacy")
    if x.retention_deletion_gap and x.personal_data is None:
        trigger("R10",None,"Personal data applicability unresolved","Privacy")
    if severity is not None and severity >= 2:
        trigger("R01" if severity==3 else "R02",None,"Critical or high finding requires human review")
    if x.evidence_sufficiency != "sufficient" or x.finding_present is None:
        trigger("R11",None,"Evidence or finding status unresolved")
    if confirmed and coverage=="covered":
        coverage="not_covered"
    if any(r in rules for r in ("R03","R04","R05","R06","R07")):
        coverage="not_covered"
    residual = max(0,impact-1) if effective else max(impact,severity if severity is not None else 0)
    return {"policy_version":POLICY_VERSION,"coverage":coverage,
            "finding_present": True if confirmed else x.finding_present,
            "finding_severity":LEVELS[severity] if severity is not None else None,
            "residual_risk":LEVELS[residual],
            "human_escalation_required":bool(rules),"rule_ids":rules,
            "routes":sorted(routes),"rationale":reasons or ["No mandatory escalation rule triggered"],
            "quarantine":x.suspected_prompt_injection or x.suspected_unauthorized_disclosure,
            "decision_provisional":True}
