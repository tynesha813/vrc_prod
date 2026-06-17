"""
Vendor Risk Center — Signal Severity Engine
============================================
Severity is NOT a property of the signal type alone.
It's the intersection of:
  - What happened (signal_type)
  - How integrated is this vendor (monitoring_tier)
  - What data could be exposed (data_sensitivity_tier)

This keeps the alert queue small and meaningful.
A DMARC gap on a low/none vendor is informational.
The same gap on a high/high vendor is review-worthy.
A breach on any vendor is urgent.
"""

from core.models import (
    SignalType, SignalSeverity, MonitoringTier, DataSensitivityTier
)


# ---------------------------------------------------------------------------
# Always-urgent signals — tier doesn't matter
# ---------------------------------------------------------------------------

ALWAYS_URGENT = {
    SignalType.BREACH_DISCLOSED,
    SignalType.ADMIN_ACCESS_ADDED,
    SignalType.CERT_EXPIRED,
    SignalType.DELETION_SLA_MISSED,
    SignalType.DPA_EXPIRING,
}

# ---------------------------------------------------------------------------
# Always-informational signals — background noise, just log it
# ---------------------------------------------------------------------------

ALWAYS_INFORMATIONAL = {
    SignalType.SUBDOMAIN_NEW,       # Log it, not inherently risky
    SignalType.CERT_EXPIRING,       # At 60 days, informational; at 14 days, review
}

# ---------------------------------------------------------------------------
# Matrix: signal_type → {(monitoring_tier, data_sensitivity_tier): severity}
# Anything not in the matrix falls back to tier_based_default()
# ---------------------------------------------------------------------------

def compute_severity(
    signal_type: SignalType,
    monitoring_tier: MonitoringTier,
    data_sensitivity_tier: DataSensitivityTier,
    context: dict = None,
) -> SignalSeverity:
    """
    Compute the appropriate severity for a signal given the vendor's tier profile.

    Args:
        signal_type:           What was detected
        monitoring_tier:       How integrated/exposed is this vendor
        data_sensitivity_tier: What data do they touch
        context:               Optional dict for signal-specific nuance
                               e.g. {"days_until_expiry": 10} for cert signals
    """
    context = context or {}

    # Hard overrides — these are always urgent regardless of tier
    if signal_type in ALWAYS_URGENT:
        return SignalSeverity.URGENT

    # Cert expiry is context-dependent
    if signal_type == SignalType.CERT_EXPIRING:
        days = context.get("days_until_expiry", 60)
        if days <= 14:
            return _tier_based(SignalSeverity.URGENT, SignalSeverity.REVIEW, monitoring_tier)
        if days <= 30:
            return _tier_based(SignalSeverity.REVIEW, SignalSeverity.INFORMATIONAL, monitoring_tier)
        return SignalSeverity.INFORMATIONAL

    # Access drift — severity scales with scope change AND tiers
    if signal_type == SignalType.ACCESS_SCOPE_EXPANDED:
        new_scope = context.get("new_scope", "read")
        if new_scope == "admin":
            return SignalSeverity.URGENT  # Always urgent regardless of tier
        if monitoring_tier == MonitoringTier.HIGH:
            return SignalSeverity.REVIEW
        return SignalSeverity.INFORMATIONAL

    if signal_type == SignalType.ACCESS_BASELINE_DRIFT:
        if monitoring_tier == MonitoringTier.HIGH:
            return SignalSeverity.REVIEW
        return SignalSeverity.INFORMATIONAL

    # Security posture signals — scale with both tiers
    if signal_type in (
        SignalType.DMARC_MISSING,
        SignalType.DMARC_DEGRADED,
        SignalType.SECURITY_HEADERS_WEAK,
        SignalType.POSTURE_DEGRADED,
    ):
        return _two_axis(
            signal_type, monitoring_tier, data_sensitivity_tier,
            high_high=SignalSeverity.REVIEW,
            high_low=SignalSeverity.REVIEW,
            low_high=SignalSeverity.REVIEW,
            low_low=SignalSeverity.INFORMATIONAL,
        )

    if signal_type == SignalType.EXPOSED_SERVICE:
        return _two_axis(
            signal_type, monitoring_tier, data_sensitivity_tier,
            high_high=SignalSeverity.URGENT,
            high_low=SignalSeverity.REVIEW,
            low_high=SignalSeverity.REVIEW,
            low_low=SignalSeverity.INFORMATIONAL,
        )

    # Compliance signals
    if signal_type == SignalType.ATTESTATION_OVERDUE:
        if data_sensitivity_tier in (DataSensitivityTier.HIGH, DataSensitivityTier.MEDIUM):
            return SignalSeverity.REVIEW
        return SignalSeverity.INFORMATIONAL

    if signal_type in (SignalType.OWNERSHIP_CHANGE, SignalType.SUBPROCESSOR_CHANGE):
        return SignalSeverity.REVIEW  # Always worth a human look

    if signal_type == SignalType.AI_USE_CASE_CHANGED:
        return SignalSeverity.REVIEW

    # Default fallback
    return _tier_based(SignalSeverity.REVIEW, SignalSeverity.INFORMATIONAL, monitoring_tier)


def _tier_based(
    high_severity: SignalSeverity,
    low_severity: SignalSeverity,
    monitoring_tier: MonitoringTier,
) -> SignalSeverity:
    """Simple one-axis: HIGH monitoring tier gets the higher severity."""
    if monitoring_tier == MonitoringTier.HIGH:
        return high_severity
    if monitoring_tier == MonitoringTier.MEDIUM:
        # Split the difference
        if high_severity == SignalSeverity.URGENT:
            return SignalSeverity.REVIEW
        return low_severity
    return low_severity


def _two_axis(
    signal_type: SignalType,
    monitoring_tier: MonitoringTier,
    data_sensitivity_tier: DataSensitivityTier,
    high_high: SignalSeverity,
    high_low: SignalSeverity,
    low_high: SignalSeverity,
    low_low: SignalSeverity,
) -> SignalSeverity:
    """Two-axis severity matrix."""
    monitoring_is_high = monitoring_tier == MonitoringTier.HIGH
    data_is_high = data_sensitivity_tier in (
        DataSensitivityTier.HIGH, DataSensitivityTier.MEDIUM
    )
    if monitoring_is_high and data_is_high:
        return high_high
    if monitoring_is_high:
        return high_low
    if data_is_high:
        return low_high
    return low_low


def should_trigger_full_review(signal_type: SignalType, severity: SignalSeverity) -> bool:
    """
    Some signals, regardless of severity, should log an Event
    and require a human to formally close the loop.
    """
    review_triggers = {
        SignalType.BREACH_DISCLOSED,
        SignalType.ADMIN_ACCESS_ADDED,
        SignalType.OWNERSHIP_CHANGE,
        SignalType.AI_USE_CASE_CHANGED,
        SignalType.SUBPROCESSOR_CHANGE,
        SignalType.DELETION_SLA_MISSED,
    }
    return signal_type in review_triggers or severity == SignalSeverity.URGENT
