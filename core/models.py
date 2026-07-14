"""
Vendor Risk Center — Core Data Models
======================================
Two-tier risk model:
  - monitoring_tier:      how closely/often do we watch this vendor?  (driven by access/integration depth)
  - data_sensitivity_tier: what's the blast radius if they're compromised? (driven by data they touch)

These are intentionally separate axes. A deeply-integrated infra vendor with no PII
is a different posture than a low-access SaaS tool sitting on top of customer PII.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
import uuid


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class MonitoringTier(str, Enum):
    HIGH   = "high"    # Daily OSINT scans, quarterly UAR, high alert sensitivity
    MEDIUM = "medium"  # Weekly scans, semi-annual UAR, normal sensitivity
    LOW    = "low"     # Monthly scans, event-triggered review only


class DataSensitivityTier(str, Enum):
    HIGH   = "high"    # PII, PHI, payment data, source code — DPA + deletion SLA required
    MEDIUM = "medium"  # Internal business data, indirect PII — DPA recommended
    LOW    = "low"     # Anonymized/aggregated only
    NONE   = "none"    # No meaningful data access


class LifecycleStage(str, Enum):
    INITIAL_REVIEW   = "initial_review"    # OSINT background, no NDA yet
    DUE_DILIGENCE    = "due_diligence"     # NDA signed, reviewing trust portal docs
    PROCUREMENT      = "procurement"       # Conditional approval, contract review
    PRIVACY_REVIEW   = "privacy_review"    # DPA, deletion SLA, data classification
    PROVISIONING     = "provisioning"      # Access being scoped and granted
    OPERATIONAL      = "operational"       # Live — continuous monitoring active
    OFFBOARDING      = "offboarding"       # Termination in progress
    TERMINATED       = "terminated"        # Fully offboarded


class SignalSeverity(str, Enum):
    INFORMATIONAL = "informational"  # Logged, never pages. Normal operations.
    REVIEW        = "review"         # Accumulates; reviewed in weekly batch.
    URGENT        = "urgent"         # Pages immediately. Breach, admin access added, severe posture drop.


class SignalType(str, Enum):
    # External / OSINT signals
    BREACH_DISCLOSED      = "breach_disclosed"
    CERT_EXPIRING         = "cert_expiring"
    CERT_EXPIRED          = "cert_expired"
    DMARC_MISSING         = "dmarc_missing"
    DMARC_DEGRADED        = "dmarc_degraded"
    SECURITY_HEADERS_WEAK = "security_headers_weak"
    EXPOSED_SERVICE       = "exposed_service"
    SUBDOMAIN_NEW         = "subdomain_new"
    POSTURE_DEGRADED      = "posture_degraded"
    # Internal / access signals
    ACCESS_SCOPE_EXPANDED = "access_scope_expanded"
    ADMIN_ACCESS_ADDED    = "admin_access_added"
    ACCESS_BASELINE_DRIFT = "access_baseline_drift"
    # Compliance signals
    ATTESTATION_OVERDUE   = "attestation_overdue"
    DPA_EXPIRING          = "dpa_expiring"
    DELETION_SLA_MISSED   = "deletion_sla_missed"
    # Lifecycle events
    OWNERSHIP_CHANGE      = "ownership_change"
    AI_USE_CASE_CHANGED   = "ai_use_case_changed"
    SUBPROCESSOR_CHANGE   = "subprocessor_change"


class AccessType(str, Enum):
    API_KEY        = "api_key"
    OAUTH          = "oauth"
    SSO_SCIM       = "sso_scim"
    SERVICE_ACCT   = "service_account"
    DIRECT_DB      = "direct_db"
    AGENT_ACCESS   = "agent_access"
    MANUAL         = "manual"


class AccessScope(str, Enum):
    READ  = "read"
    WRITE = "write"
    ADMIN = "admin"


class AttestationType(str, Enum):
    DPA_ON_FILE          = "dpa_on_file"
    DELETION_CONFIRMED   = "deletion_confirmed"
    SUBPROCESSOR_LIST    = "subprocessor_list_reviewed"
    AI_DATA_HANDLING     = "ai_data_handling_confirmed"
    ANNUAL_SECURITY_REVIEW = "annual_security_review"


class EventType(str, Enum):
    """Events that trigger a full human review regardless of monitoring schedule."""
    BREACH_DETECTED         = "breach_detected"
    OWNERSHIP_CHANGE        = "ownership_change"
    ADMIN_ACCESS_ADDED      = "admin_access_added"
    SCOPE_SIGNIFICANTLY_EXPANDED = "scope_significantly_expanded"
    AI_USE_CASE_CHANGED     = "ai_use_case_changed"
    DPA_LAPSED              = "dpa_lapsed"
    DELETION_SLA_MISSED     = "deletion_sla_missed"
    SUBPROCESSOR_CHANGE     = "subprocessor_change"
    MANUAL_FLAG             = "manual_flag"


# ---------------------------------------------------------------------------
# Core Entities
# ---------------------------------------------------------------------------

@dataclass
class Vendor:
    """
    Central entity. Everything else hangs off a Vendor record.

    Risk posture is expressed as two separate tiers, not a single combined rating.
    This avoids the common collapse where a "medium" vendor could mean anything
    from "low access, medium data" to "medium access, low data."
    """
    id:                    str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id:               str = ""                          # Owning user
    name:                  str = ""
    domain:                str = ""                          # e.g. "vendor.com" — seed for OSINT
    description:           str = ""
    owner:                 str = ""                          # Internal owner (team/person)
    stage:                 LifecycleStage = LifecycleStage.INITIAL_REVIEW

    # Two-tier risk model
    monitoring_tier:       MonitoringTier       = MonitoringTier.MEDIUM
    data_sensitivity_tier: DataSensitivityTier  = DataSensitivityTier.NONE

    # AI vendor flag — triggers additional registry fields
    is_ai_vendor:          bool = False
    ai_use_cases:          list = field(default_factory=list)   # free-text list of use cases
    ai_trains_on_our_data: Optional[bool] = None
    ai_model_type:         str = ""                              # e.g. "LLM", "CV", "embedding"

    # Key dates
    created_at:            datetime = field(default_factory=datetime.utcnow)
    onboarded_at:          Optional[datetime] = None
    last_reviewed_at:      Optional[datetime] = None
    next_attestation_due:  Optional[datetime] = None

    # Contract/legal
    contract_expiry:       Optional[datetime] = None
    dpa_on_file:           bool = False
    dpa_expiry:            Optional[datetime] = None
    nda_signed:            bool = False

    # Notes
    notes:                 str = ""

    def monitoring_scan_frequency_days(self) -> int:
        """How often OSINT scans should run, in days."""
        return {
            MonitoringTier.HIGH:   1,
            MonitoringTier.MEDIUM: 7,
            MonitoringTier.LOW:    30,
        }[self.monitoring_tier]

    def uar_frequency_days(self) -> Optional[int]:
        """User Access Review cadence. None = not required (no meaningful access)."""
        return {
            MonitoringTier.HIGH:   90,   # quarterly
            MonitoringTier.MEDIUM: 180,  # semi-annual
            MonitoringTier.LOW:    None, # event-triggered only
        }[self.monitoring_tier]

    def requires_dpa(self) -> bool:
        return self.data_sensitivity_tier in (
            DataSensitivityTier.HIGH, DataSensitivityTier.MEDIUM
        )

    def requires_deletion_sla(self) -> bool:
        return self.data_sensitivity_tier == DataSensitivityTier.HIGH


@dataclass
class VendorIntegration:
    """
    Access snapshot — not live IAM data. Represents what we *know* a vendor has access to
    as of a given point in time. Drift is detected by comparing snapshots over time.

    Intentionally NOT a live IAM connector — we consume access data, we don't manage it.
    """
    id:              str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id:         str = ""        # Owning user
    vendor_id:       str = ""
    system_name:     str = ""        # "Salesforce", "AWS prod", "GitHub", etc. — just a label
    access_type:     AccessType = AccessType.API_KEY
    scope:           AccessScope = AccessScope.READ
    description:     str = ""        # What does this integration actually do?
    is_admin:        bool = False     # Admin/write access — requires UAR monitoring
    snapshot_date:   datetime = field(default_factory=datetime.utcnow)
    source:          str = "manual"  # "manual" | "csv_import" | "api" (future)
    baseline_locked: bool = False    # True once this snapshot becomes the drift reference
    notes:           str = ""

    def alert_on_change(self) -> bool:
        """Admin access additions always trigger an urgent alert regardless of tier."""
        return self.is_admin or self.scope == AccessScope.ADMIN


@dataclass
class Signal:
    """
    A risk signal — OSINT finding, access drift event, or compliance flag.

    Severity is NOT derived from signal type alone.
    It's the intersection of signal type + vendor's monitoring/data sensitivity tiers.
    A DMARC_MISSING on a LOW/NONE vendor is INFORMATIONAL.
    The same signal on a HIGH/HIGH vendor is REVIEW or URGENT.
    """
    id:          str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id:     str = ""        # Owning user
    vendor_id:   str = ""
    signal_type: SignalType = SignalType.POSTURE_DEGRADED
    severity:    SignalSeverity = SignalSeverity.INFORMATIONAL
    title:       str = ""
    detail:      str = ""
    source:      str = ""           # "osint_collector" | "access_monitor" | "manual" | etc.
    detected_at: datetime = field(default_factory=datetime.utcnow)
    reviewed:    bool = False
    reviewed_at: Optional[datetime] = None
    reviewed_by: str = ""
    resolution:  str = ""
    triggers_full_review: bool = False   # If True, logs an Event record too


@dataclass
class Attestation:
    """
    Tracks the human-confirmable controls that can't be monitored externally.
    Primarily relevant for vendors with data sensitivity tier of MEDIUM or HIGH.
    Examples: DPA on file, deletion confirmed, subprocessor list reviewed.
    """
    id:               str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id:          str = ""        # Owning user
    vendor_id:        str = ""
    attestation_type: AttestationType = AttestationType.DPA_ON_FILE
    confirmed:        bool = False
    confirmed_at:     Optional[datetime] = None
    confirmed_by:     str = ""
    due_date:         Optional[datetime] = None
    expiry_date:      Optional[datetime] = None   # When this needs re-confirmation
    evidence_ref:     str = ""                    # Link or doc reference
    notes:            str = ""

    def is_overdue(self) -> bool:
        if not self.confirmed and self.due_date:
            return datetime.utcnow() > self.due_date
        return False

    def is_expiring_soon(self, days: int = 30) -> bool:
        if self.expiry_date:
            delta = self.expiry_date - datetime.utcnow()
            return 0 < delta.days <= days
        return False


@dataclass
class Event:
    """
    Event log — records things that happened that may trigger a full human review.
    Distinct from Signals (operational monitoring) in that Events are lifecycle milestones
    or trigger conditions: breach confirmed, ownership changed, scope significantly expanded.

    Calendar-based reassessment is intentionally NOT the primary trigger here.
    Events drive full reviews. Signals drive alert queues.
    """
    id:           str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id:      str = ""        # Owning user
    vendor_id:    str = ""
    event_type:   EventType = EventType.MANUAL_FLAG
    title:        str = ""
    detail:       str = ""
    occurred_at:  datetime = field(default_factory=datetime.utcnow)
    logged_by:    str = ""           # "system" | user name
    review_required: bool = True
    review_completed: bool = False
    review_completed_at: Optional[datetime] = None
    review_completed_by: str = ""
    outcome:      str = ""           # What was decided/done
