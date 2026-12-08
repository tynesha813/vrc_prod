"""Populate native VRC records in a NEW isolated database only.
Run: python -m core.seed_synthetic --email EXISTING_ACCOUNT_EMAIL
Requires an existing user in an otherwise empty isolated VRC database.
Never run against a populated supplier database.
"""
import argparse
import os
import json
from pathlib import Path
from datetime import datetime, timedelta
from core import db
from core.models import (Vendor, VendorIntegration, Signal, Attestation, Event,
    MonitoringTier, DataSensitivityTier, LifecycleStage, AccessType, AccessScope,
    SignalType, SignalSeverity, AttestationType, EventType)

def seed(user_id):
    if not os.environ.get("VRC_DB_PATH") or db.DB_PATH.name != "vrc_synthetic.db":
        raise ValueError("Set VRC_DB_PATH to a separate vrc_synthetic.db file.")
    db.init_db()
    if not db.get_user(user_id):
        raise ValueError("Create an account in the isolated VRC environment first.")
    if db.list_vendors():
        raise ValueError("Refusing to seed a nonempty supplier database.")
    fixture = Path(__file__).resolve().parents[1] / "frontend/src/demo/portfolio.json"
    rows = json.loads(fixture.read_text(encoding="utf-8"))["vendors"]
    now = datetime.utcnow()
    for n, row in enumerate(rows, 1):
        tier = "high" if n <= 16 else "medium" if n <= 35 else "low"
        ai = row["category"] == "AI models and applications"
        stage = LifecycleStage(row["stage"])
        v = Vendor(id=row["id"], user_id=user_id, name=row["name"],
            domain="", description="Synthetic supplier: " + row["category"],
            owner=["Security","Platform Engineering","Procurement","Privacy"][n%4],
            stage=stage, monitoring_tier=MonitoringTier(tier),
            data_sensitivity_tier=DataSensitivityTier(["high","medium","low"][n%3]),
            is_ai_vendor=ai, ai_use_cases=["Synthetic inference workflow"] if ai else [],
            ai_model_type="LLM" if ai else "", nda_signed=stage!=LifecycleStage.INITIAL_REVIEW,
            notes="Fictional scenario: "+row["scenario"]+"; proposed risk label: "+row["risk"])
        db.upsert_vendor(v)
        if stage in (LifecycleStage.OPERATIONAL, LifecycleStage.OFFBOARDING):
            scope = AccessScope.WRITE if tier=="high" else AccessScope.READ
            db.upsert_integration(VendorIntegration(id=v.id+"-integration",user_id=user_id,
                vendor_id=v.id,system_name="Synthetic application "+str(n),
                access_type=AccessType.SERVICE_ACCT,scope=scope,baseline_locked=True,
                source="manual",description="Synthetic access snapshot"))
        db.upsert_attestation(Attestation(id=v.id+"-review",user_id=user_id,vendor_id=v.id,
            attestation_type=AttestationType.ANNUAL_SECURITY_REVIEW,confirmed=n>16,
            due_date=now+timedelta(days=-10 if n<=8 else 30),
            notes="Synthetic attestation"))
        if n<=35:
            db.insert_signal(Signal(id=v.id+"-signal",user_id=user_id,vendor_id=v.id,
                signal_type=SignalType.POSTURE_DEGRADED,
                severity=SignalSeverity.REVIEW,title=row["scenario"],
                detail="Synthetic scenario; not an observed external signal.",
                source="synthetic_fixture"))
        if n<=16:
            db.insert_event(Event(id=v.id+"-event",user_id=user_id,vendor_id=v.id,
                event_type=EventType.MANUAL_FLAG,title="Synthetic review: "+row["scenario"],
                detail="Fictional review scenario",logged_by="synthetic_fixture"))
    print("Created",len(rows),"native supplier records for",user_id)

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email",required=True)
    args = parser.parse_args()
    if not os.environ.get("VRC_DB_PATH") or db.DB_PATH.name != "vrc_synthetic.db":
        parser.error("Set VRC_DB_PATH to a separate vrc_synthetic.db file.")
    db.init_db()
    user = db.get_user_by_email(args.email)
    if not user:
        parser.error("Register this account in the isolated application first.")
    seed(user.id)
