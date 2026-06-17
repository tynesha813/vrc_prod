"""
Vendor Risk Center — Background Scheduler
==========================================
Runs on FastAPI startup. Uses APScheduler to:
  1. Check every hour which vendors are due for an OSINT scan
  2. Run due scans respecting per-vendor cadence (monitoring tier)
  3. Check attestation due dates and emit signals for overdue items
  4. Run access drift check if baseline snapshots exist

Nothing here fires a human alert directly — it emits Signal records
which the dashboard surfaces. Severity engine decides what's urgent.
"""

import logging
from datetime import datetime, timezone, timedelta

logger = logging.getLogger("vrc.scheduler")

_scheduler = None


def start_scheduler():
    global _scheduler
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        _scheduler = BackgroundScheduler(timezone="UTC")
        _scheduler.add_job(run_due_scans,         "interval", hours=1,  id="osint_scan")
        _scheduler.add_job(check_attestations,    "interval", hours=6,  id="attestation_check")
        _scheduler.add_job(check_access_drift,    "interval", hours=12, id="access_drift")
        _scheduler.start()
        logger.info("Scheduler started — OSINT every 1h, attestation check every 6h, drift every 12h")
    except ImportError:
        logger.warning("APScheduler not installed — scheduler disabled. pip install apscheduler")
    except Exception as e:
        logger.error(f"Scheduler failed to start: {e}")


def stop_scheduler():
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")


def run_due_scans():
    """Scan all vendors that are due based on their monitoring tier cadence."""
    try:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from core import db
        from collectors.runner import run_scan

        vendors = db.list_vendors()
        active_stages = {"operational", "due_diligence", "initial_review", "provisioning"}
        due = [
            v for v in vendors
            if v.domain and v.stage.value in active_stages
            and _is_scan_due(v)
        ]

        if due:
            logger.info(f"Scheduler: {len(due)} vendors due for scan")
            for vendor in due:
                try:
                    run_scan(vendor, force=False)
                except Exception as e:
                    logger.error(f"Scan failed for {vendor.name}: {e}")
        else:
            logger.debug("Scheduler: no vendors due for scan")

    except Exception as e:
        logger.error(f"run_due_scans error: {e}")


def _is_scan_due(vendor) -> bool:
    """Returns True if vendor's next scan is due now."""
    if not vendor.last_reviewed_at:
        return True
    freq = vendor.monitoring_scan_frequency_days()
    last = vendor.last_reviewed_at
    if hasattr(last, 'tzinfo') and last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    next_due = last + timedelta(days=freq)
    return datetime.now(timezone.utc) >= next_due


def check_attestations():
    """
    Emit signals for overdue or expiring attestations.
    Only runs for vendors with data sensitivity tier medium or high.
    """
    try:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from core import db
        from core.models import (
            Signal, SignalType, DataSensitivityTier
        )
        from core.severity_engine import compute_severity, should_trigger_full_review

        vendors = db.list_vendors()
        relevant = [
            v for v in vendors
            if v.data_sensitivity_tier in (
                DataSensitivityTier.HIGH, DataSensitivityTier.MEDIUM
            )
        ]

        for vendor in relevant:
            attestations = db.get_attestations(vendor.id)
            for a in attestations:
                if a.is_overdue():
                    _maybe_emit_signal(
                        vendor,
                        SignalType.ATTESTATION_OVERDUE,
                        f"Attestation overdue: {a.attestation_type.value.replace('_', ' ')}",
                        f"Due date was {a.due_date.date() if a.due_date else 'unknown'}. Not yet confirmed.",
                    )
                elif a.is_expiring_soon(days=30):
                    _maybe_emit_signal(
                        vendor,
                        SignalType.DPA_EXPIRING,
                        f"Attestation expiring soon: {a.attestation_type.value.replace('_', ' ')}",
                        f"Expires {a.expiry_date.date() if a.expiry_date else 'unknown'}. Schedule renewal.",
                    )

    except Exception as e:
        logger.error(f"check_attestations error: {e}")


def check_access_drift():
    """
    Compare current integration snapshots against locked baselines.
    Emits ACCESS_BASELINE_DRIFT signals for vendors where scope has changed.
    """
    try:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from monitors.access_drift import check_vendor_drift
        from core import db

        vendors = db.list_vendors()
        operational = [v for v in vendors if v.stage.value == "operational"]
        for vendor in operational:
            try:
                check_vendor_drift(vendor)
            except Exception as e:
                logger.error(f"Drift check failed for {vendor.name}: {e}")

    except Exception as e:
        logger.error(f"check_access_drift error: {e}")


def _maybe_emit_signal(vendor, signal_type, title, detail):
    """Emit a signal only if one isn't already open for this vendor+type."""
    from core import db
    from core.models import Signal
    from core.severity_engine import compute_severity, should_trigger_full_review

    existing = db.get_signals(vendor_id=vendor.id, reviewed=False)
    if any(s.signal_type == signal_type for s in existing):
        return

    severity = compute_severity(
        signal_type=signal_type,
        monitoring_tier=vendor.monitoring_tier,
        data_sensitivity_tier=vendor.data_sensitivity_tier,
    )
    signal = Signal(
        vendor_id=vendor.id,
        signal_type=signal_type,
        severity=severity,
        title=title,
        detail=detail,
        source="scheduler",
        triggers_full_review=should_trigger_full_review(signal_type, severity),
    )
    db.insert_signal(signal)
    logger.info(f"Signal emitted: [{severity.value}] {title} ({vendor.name})")
