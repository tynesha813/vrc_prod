"""
Vendor Risk Center — Access Drift Monitor
==========================================
Compares the current state of a vendor's integration snapshots
against the locked baseline to detect scope changes.

Design:
  - "Baseline" = the last snapshot where baseline_locked=True
  - "Current" = all snapshots for the vendor (latest per system_name)
  - Drift = any difference in scope, access_type, or new system added

This module does NOT pull live from Okta/AWS/etc.
It works with whatever snapshot data exists in the DB.
The data gets there manually, via CSV import, or eventually via API
connectors — but this module just diffs what's recorded.

Called by:
  - scheduler.check_access_drift() every 12h
  - POST /api/scans/{vendor_id} (on-demand)
  - Manually: python -m monitors.access_drift <vendor_name>
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from datetime import datetime, timezone
from typing import Optional

from core import db
from core.models import (
    Vendor, VendorIntegration, Signal, Event,
    SignalType, SignalSeverity, EventType, AccessScope,
)
from core.severity_engine import compute_severity, should_trigger_full_review


def check_vendor_drift(vendor: Vendor) -> list[Signal]:
    """
    Run drift detection for a single vendor.
    Returns list of Signal objects emitted (already persisted to DB).
    """
    integrations = db.get_integrations(vendor.id)
    if not integrations:
        return []

    baseline = [i for i in integrations if i.baseline_locked]
    current  = [i for i in integrations if not i.baseline_locked]

    if not baseline:
        return []

    # Build lookup: system_name -> integration for baseline
    baseline_map = {i.system_name: i for i in baseline}
    current_map  = {i.system_name: i for i in current}

    signals_emitted = []

    # Check for new systems not in baseline
    for name, curr in current_map.items():
        if name not in baseline_map:
            signal_type = (
                SignalType.ADMIN_ACCESS_ADDED
                if curr.is_admin or curr.scope == AccessScope.ADMIN
                else SignalType.ACCESS_SCOPE_EXPANDED
            )
            sig = _emit_signal(
                vendor=vendor,
                signal_type=signal_type,
                title=f"New system access: {name}",
                detail=f"{vendor.name} has a new integration snapshot for '{name}' "
                       f"({curr.access_type.value}, {curr.scope.value} scope) "
                       f"that was not in the locked baseline.",
                context={"new_scope": curr.scope.value},
            )
            if sig:
                signals_emitted.append(sig)

    # Check for scope changes in existing systems
    for name, base in baseline_map.items():
        curr = current_map.get(name)
        if not curr:
            continue

        # Scope escalation
        scope_rank = {"read": 1, "write": 2, "admin": 3}
        base_rank = scope_rank.get(base.scope.value, 0)
        curr_rank = scope_rank.get(curr.scope.value, 0)

        if curr_rank > base_rank:
            signal_type = (
                SignalType.ADMIN_ACCESS_ADDED
                if curr.scope == AccessScope.ADMIN
                else SignalType.ACCESS_SCOPE_EXPANDED
            )
            sig = _emit_signal(
                vendor=vendor,
                signal_type=signal_type,
                title=f"Scope escalation on {name}: {base.scope.value} → {curr.scope.value}",
                detail=f"{vendor.name}'s access to '{name}' has escalated from "
                       f"{base.scope.value} to {curr.scope.value} since the locked baseline "
                       f"({base.snapshot_date.date() if base.snapshot_date else 'unknown'}).",
                context={"new_scope": curr.scope.value, "old_scope": base.scope.value},
            )
            if sig:
                signals_emitted.append(sig)

        # Admin flag added
        elif curr.is_admin and not base.is_admin:
            sig = _emit_signal(
                vendor=vendor,
                signal_type=SignalType.ADMIN_ACCESS_ADDED,
                title=f"Admin flag added on {name}",
                detail=f"{vendor.name}'s integration for '{name}' now has admin flag set, "
                       f"which was not present in the baseline snapshot.",
                context={"new_scope": "admin"},
            )
            if sig:
                signals_emitted.append(sig)

        # Access type change (e.g. api_key → oauth — worth noting, not always bad)
        elif curr.access_type != base.access_type:
            sig = _emit_signal(
                vendor=vendor,
                signal_type=SignalType.ACCESS_BASELINE_DRIFT,
                title=f"Access type changed on {name}: {base.access_type.value} → {curr.access_type.value}",
                detail=f"{vendor.name}'s integration for '{name}' changed access mechanism "
                       f"from {base.access_type.value} to {curr.access_type.value}. "
                       f"Verify this change was intentional.",
                context={},
            )
            if sig:
                signals_emitted.append(sig)

    return signals_emitted


def _emit_signal(
    vendor: Vendor,
    signal_type: SignalType,
    title: str,
    detail: str,
    context: dict,
) -> Optional[Signal]:
    """
    Emit a signal if not already open for this vendor + signal_type.
    Also logs an Event for signals that trigger full review.
    """
    existing = db.get_signals(vendor_id=vendor.id, reviewed=False)
    if any(s.signal_type == signal_type and s.title == title for s in existing):
        return None

    severity = compute_severity(
        signal_type=signal_type,
        monitoring_tier=vendor.monitoring_tier,
        data_sensitivity_tier=vendor.data_sensitivity_tier,
        context=context,
    )
    triggers = should_trigger_full_review(signal_type, severity)

    signal = Signal(
        vendor_id=vendor.id,
        signal_type=signal_type,
        severity=severity,
        title=title,
        detail=detail,
        source="access_drift_monitor",
        detected_at=datetime.now(timezone.utc),
        triggers_full_review=triggers,
    )
    db.insert_signal(signal)

    if triggers:
        event_type_map = {
            SignalType.ADMIN_ACCESS_ADDED:    EventType.ADMIN_ACCESS_ADDED,
            SignalType.ACCESS_SCOPE_EXPANDED: EventType.SCOPE_SIGNIFICANTLY_EXPANDED,
            SignalType.ACCESS_BASELINE_DRIFT: EventType.MANUAL_FLAG,
        }
        event = Event(
            vendor_id=vendor.id,
            event_type=event_type_map.get(signal_type, EventType.MANUAL_FLAG),
            title=f"Review required: {title}",
            detail=detail,
            occurred_at=datetime.now(timezone.utc),
            logged_by="access_drift_monitor",
            review_required=True,
        )
        db.insert_event(event)

    return signal


def lock_baseline(vendor_id: str):
    """
    Promote current (unlocked) snapshots to baseline.
    Call this after reviewing and approving a vendor's current access state.
    """
    from core.db import get_conn
    with get_conn() as conn:
        # Lock all current snapshots
        conn.execute(
            "UPDATE vendor_integrations SET baseline_locked=1 WHERE vendor_id=?",
            (vendor_id,)
        )


if __name__ == "__main__":
    db.init_db()
    name = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else None
    if name:
        vendor = db.get_vendor_by_name(name)
        if not vendor:
            print(f"Vendor '{name}' not found")
            sys.exit(1)
        signals = check_vendor_drift(vendor)
        print(f"Drift check for {vendor.name}: {len(signals)} signal(s) emitted")
        for s in signals:
            print(f"  [{s.severity.value.upper()}] {s.title}")
    else:
        vendors = db.list_vendors()
        for v in [v for v in vendors if v.stage.value == "operational"]:
            signals = check_vendor_drift(v)
            if signals:
                print(f"{v.name}: {len(signals)} drift signal(s)")
