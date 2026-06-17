"""
Vendor Risk Center — Scan Runner
==================================
Bridges the OSINT collector → Signal records in the DB.

Responsibilities:
  - Run a scan for one vendor or all vendors due for a scan
  - Translate CheckResults → Signal objects using the severity engine
  - Avoid duplicate signal insertion (same check + same day = skip)
  - Log Events for signals that trigger full review
  - Update vendor.last_reviewed_at on completion
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from datetime import datetime, timezone, timedelta
from typing import Optional

from collectors.osint import scan_vendor, CheckResult, OSINTReport
from core import db
from core.models import (
    Vendor, Signal, Event,
    SignalType, SignalSeverity, EventType,
    MonitoringTier,
)
from core.severity_engine import compute_severity, should_trigger_full_review

# Map collector check names / signal_type_on_fail strings → SignalType enum
SIGNAL_TYPE_MAP = {
    "cert_expired":          SignalType.CERT_EXPIRED,
    "cert_expiring":         SignalType.CERT_EXPIRING,
    "dmarc_missing":         SignalType.DMARC_MISSING,
    "dmarc_degraded":        SignalType.DMARC_DEGRADED,
    "security_headers_weak": SignalType.SECURITY_HEADERS_WEAK,
    "exposed_service":       SignalType.EXPOSED_SERVICE,
    "breach_disclosed":      SignalType.BREACH_DISCLOSED,
    "posture_degraded":      SignalType.POSTURE_DEGRADED,
    "subdomain_new":         SignalType.SUBDOMAIN_NEW,
}


def run_scan(vendor: Vendor, force: bool = False) -> OSINTReport:
    """
    Run OSINT scan for a single vendor and persist findings as Signals.

    Args:
        vendor: Vendor record to scan
        force:  If True, scan even if vendor was recently scanned
    """
    if not vendor.domain:
        print(f"  [skip] {vendor.name} — no domain configured")
        return None

    # Respect scan cadence unless forced
    if not force and vendor.last_reviewed_at:
        freq = vendor.monitoring_scan_frequency_days()
        next_due = vendor.last_reviewed_at + timedelta(days=freq)
        if datetime.now(timezone.utc) < next_due.replace(tzinfo=timezone.utc):
            print(f"  [skip] {vendor.name} — next scan due {next_due.date()}")
            return None

    print(f"  [scan] {vendor.name} ({vendor.domain})...")
    report = scan_vendor(vendor.domain, vendor.name)

    # Translate failures → Signals
    signals_emitted = 0
    for check in report.failed_checks():
        if not check.signal_type_on_fail:
            continue  # This failure doesn't map to a signal

        signal_type = SIGNAL_TYPE_MAP.get(check.signal_type_on_fail)
        if not signal_type:
            continue

        severity = compute_severity(
            signal_type=signal_type,
            monitoring_tier=vendor.monitoring_tier,
            data_sensitivity_tier=vendor.data_sensitivity_tier,
            context=check.signal_context,
        )

        triggers_review = should_trigger_full_review(signal_type, severity)

        # Dedup: don't re-emit the same signal type for the same vendor within 24h
        existing = db.get_signals(
            vendor_id=vendor.id,
            reviewed=False,
        )
        already_open = any(
            s.signal_type == signal_type
            for s in existing
        )
        if already_open:
            continue

        signal = Signal(
            vendor_id=vendor.id,
            signal_type=signal_type,
            severity=severity,
            title=f"{check.check_name.replace('_', ' ').title()}: {check.detail[:80]}",
            detail=check.detail,
            source="osint_collector",
            detected_at=report.scanned_at,
            triggers_full_review=triggers_review,
        )
        db.insert_signal(signal)
        signals_emitted += 1

        # Log an Event for signals that require full human review
        if triggers_review:
            event_type = _signal_to_event_type(signal_type)
            event = Event(
                vendor_id=vendor.id,
                event_type=event_type,
                title=f"Review required: {signal.title[:100]}",
                detail=signal.detail,
                occurred_at=report.scanned_at,
                logged_by="osint_runner",
                review_required=True,
            )
            db.insert_event(event)

    # Update vendor scan timestamp
    vendor.last_reviewed_at = report.scanned_at.replace(tzinfo=None)
    db.upsert_vendor(vendor)

    passed = len(report.passed_checks())
    failed = len(report.failed_checks())
    print(f"         {passed} passed, {failed} failed, {signals_emitted} signals emitted")
    return report


def run_due_scans(force_all: bool = False):
    """Scan all vendors that are due for a scan based on their monitoring tier cadence."""
    vendors = db.list_vendors()
    operational = [
        v for v in vendors
        if v.domain and v.stage.value in (
            "operational", "due_diligence", "initial_review", "provisioning"
        )
    ]

    print(f"\nRunning due scans for {len(operational)} vendors...\n")
    for vendor in operational:
        run_scan(vendor, force=force_all)
    print("\nDone.")


def _signal_to_event_type(signal_type: SignalType) -> EventType:
    mapping = {
        SignalType.BREACH_DISCLOSED:      EventType.BREACH_DETECTED,
        SignalType.ADMIN_ACCESS_ADDED:    EventType.ADMIN_ACCESS_ADDED,
        SignalType.AI_USE_CASE_CHANGED:   EventType.AI_USE_CASE_CHANGED,
        SignalType.SUBPROCESSOR_CHANGE:   EventType.SUBPROCESSOR_CHANGE,
        SignalType.DELETION_SLA_MISSED:   EventType.DELETION_SLA_MISSED,
        SignalType.OWNERSHIP_CHANGE:      EventType.OWNERSHIP_CHANGE,
    }
    return mapping.get(signal_type, EventType.MANUAL_FLAG)


if __name__ == "__main__":
    db.init_db()
    import sys
    if len(sys.argv) > 1:
        # Scan a specific vendor by name
        name = " ".join(sys.argv[1:])
        vendor = db.get_vendor_by_name(name)
        if not vendor:
            print(f"Vendor '{name}' not found. Available vendors:")
            for v in db.list_vendors():
                print(f"  {v.name}")
        else:
            run_scan(vendor, force=True)
    else:
        run_due_scans(force_all="--force" in sys.argv)
