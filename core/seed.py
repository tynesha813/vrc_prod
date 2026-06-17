"""
Vendor Risk Center — Seed Data
================================
Populates the DB with realistic example vendors across the lifecycle,
so the dashboard has real data to show on first launch.

Run: python -m core.seed
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from datetime import datetime, timedelta
from core.models import (
    Vendor, VendorIntegration, Signal, Attestation, Event,
    MonitoringTier, DataSensitivityTier, LifecycleStage,
    SignalType, SignalSeverity, AccessType, AccessScope,
    AttestationType, EventType
)
from core import db


def seed():
    db.init_db()

    # ------------------------------------------------------------------
    # Vendor 1: Salesforce — operational, high/high, deep integration
    # ------------------------------------------------------------------
    sf = Vendor(
        id="v-salesforce",
        name="Salesforce",
        domain="salesforce.com",
        description="CRM platform — stores customer PII and sales pipeline data.",
        owner="Revenue Ops",
        stage=LifecycleStage.OPERATIONAL,
        monitoring_tier=MonitoringTier.HIGH,
        data_sensitivity_tier=DataSensitivityTier.HIGH,
        is_ai_vendor=True,
        ai_use_cases=["Einstein AI lead scoring", "Predictive analytics"],
        ai_trains_on_our_data=False,
        ai_model_type="ML/predictive",
        onboarded_at=datetime(2022, 3, 1),
        last_reviewed_at=datetime(2024, 11, 15),
        dpa_on_file=True,
        dpa_expiry=datetime(2025, 11, 15),
        nda_signed=True,
        contract_expiry=datetime(2026, 2, 28),
    )
    db.upsert_vendor(sf)

    db.upsert_integration(VendorIntegration(
        id="i-sf-oauth", vendor_id=sf.id,
        system_name="Core CRM (Production)",
        access_type=AccessType.OAUTH,
        scope=AccessScope.WRITE,
        description="Full CRM read/write via OAuth. Manages contacts, opportunities, accounts.",
        is_admin=False, baseline_locked=True,
    ))
    db.upsert_integration(VendorIntegration(
        id="i-sf-api", vendor_id=sf.id,
        system_name="Data Warehouse Sync",
        access_type=AccessType.API_KEY,
        scope=AccessScope.READ,
        description="Nightly export of opportunity data to internal DW.",
        is_admin=False, baseline_locked=True,
    ))

    db.insert_signal(Signal(
        id="s-sf-dpa", vendor_id=sf.id,
        signal_type=SignalType.DPA_EXPIRING,
        severity=SignalSeverity.URGENT,
        title="DPA expiring in 28 days",
        detail="DPA effective 2024-11-15 expires 2025-11-15. Renewal required before expiry.",
        source="attestation_monitor",
        detected_at=datetime.utcnow() - timedelta(days=2),
        triggers_full_review=True,
    ))

    db.upsert_attestation(Attestation(
        id="a-sf-dpa", vendor_id=sf.id,
        attestation_type=AttestationType.DPA_ON_FILE,
        confirmed=True,
        confirmed_at=datetime(2024, 11, 15),
        confirmed_by="privacy@company.com",
        expiry_date=datetime(2025, 11, 15),
        evidence_ref="legal/dpa/salesforce-2024.pdf",
    ))
    db.upsert_attestation(Attestation(
        id="a-sf-del", vendor_id=sf.id,
        attestation_type=AttestationType.DELETION_CONFIRMED,
        confirmed=False,
        due_date=datetime.utcnow() + timedelta(days=45),
        notes="Annual deletion audit pending. Confirm data removed per Art. 17 request log.",
    ))

    # ------------------------------------------------------------------
    # Vendor 2: OpenAI — operational, high/high, AI vendor
    # ------------------------------------------------------------------
    oai = Vendor(
        id="v-openai",
        name="OpenAI",
        domain="openai.com",
        description="LLM API provider. Used for document summarization and internal Q&A assistant.",
        owner="Platform Engineering",
        stage=LifecycleStage.OPERATIONAL,
        monitoring_tier=MonitoringTier.HIGH,
        data_sensitivity_tier=DataSensitivityTier.HIGH,
        is_ai_vendor=True,
        ai_use_cases=["Document summarization", "Internal Q&A assistant"],
        ai_trains_on_our_data=False,
        ai_model_type="LLM",
        onboarded_at=datetime(2023, 6, 1),
        last_reviewed_at=datetime(2024, 6, 1),
        dpa_on_file=True,
        dpa_expiry=datetime(2025, 6, 1),
        nda_signed=False,
        contract_expiry=datetime(2025, 12, 31),
    )
    db.upsert_vendor(oai)

    db.upsert_integration(VendorIntegration(
        id="i-oai-api", vendor_id=oai.id,
        system_name="GPT-4o API",
        access_type=AccessType.API_KEY,
        scope=AccessScope.WRITE,
        description="Inference API — sends document text for summarization. No persistent storage per DPA.",
        is_admin=False, baseline_locked=True,
    ))

    db.insert_signal(Signal(
        id="s-oai-cert", vendor_id=oai.id,
        signal_type=SignalType.CERT_EXPIRING,
        severity=SignalSeverity.INFORMATIONAL,
        title="TLS certificate renewing soon",
        detail="api.openai.com cert expires in 42 days. Normal renewal cycle — no action required.",
        source="osint_collector",
        detected_at=datetime.utcnow() - timedelta(hours=6),
    ))

    # ------------------------------------------------------------------
    # Vendor 3: Rippling — due diligence stage, NDA signed
    # ------------------------------------------------------------------
    rip = Vendor(
        id="v-rippling",
        name="Rippling",
        domain="rippling.com",
        description="HR/payroll platform evaluation. Would handle employee PII and payroll data.",
        owner="People Ops",
        stage=LifecycleStage.DUE_DILIGENCE,
        monitoring_tier=MonitoringTier.HIGH,
        data_sensitivity_tier=DataSensitivityTier.HIGH,
        nda_signed=True,
        notes="NDA signed 2025-08-01. Awaiting SOC 2 Type II and pentest summary from trust portal.",
    )
    db.upsert_vendor(rip)

    db.insert_signal(Signal(
        id="s-rip-dmarc", vendor_id=rip.id,
        signal_type=SignalType.DMARC_MISSING,
        severity=SignalSeverity.REVIEW,
        title="DMARC policy missing on rippling.com",
        detail="DNS lookup returned no DMARC record. Raises phishing risk — flag for due diligence review.",
        source="osint_collector",
        detected_at=datetime.utcnow() - timedelta(days=1),
    ))

    # ------------------------------------------------------------------
    # Vendor 4: Datadog — operational, high monitoring, low data sensitivity
    # High monitoring because deep infra integration; low data because no PII
    # ------------------------------------------------------------------
    dd = Vendor(
        id="v-datadog",
        name="Datadog",
        domain="datadoghq.com",
        description="Observability platform. Receives infrastructure metrics, logs, traces. No customer PII.",
        owner="Platform Engineering",
        stage=LifecycleStage.OPERATIONAL,
        monitoring_tier=MonitoringTier.HIGH,
        data_sensitivity_tier=DataSensitivityTier.LOW,
        onboarded_at=datetime(2021, 9, 1),
        last_reviewed_at=datetime(2024, 9, 1),
        dpa_on_file=False,
        nda_signed=True,
        contract_expiry=datetime(2026, 8, 31),
    )
    db.upsert_vendor(dd)

    db.upsert_integration(VendorIntegration(
        id="i-dd-agent", vendor_id=dd.id,
        system_name="AWS Production — Datadog Agent",
        access_type=AccessType.SERVICE_ACCT,
        scope=AccessScope.READ,
        description="Agent installed on EC2 fleet. Reads metrics/logs, no write access to infra.",
        is_admin=False, baseline_locked=True,
    ))
    db.upsert_integration(VendorIntegration(
        id="i-dd-admin", vendor_id=dd.id,
        system_name="Datadog Admin Console",
        access_type=AccessType.SSO_SCIM,
        scope=AccessScope.ADMIN,
        description="Platform Eng team has admin access to configure dashboards and alerts.",
        is_admin=True, baseline_locked=True,
    ))

    # ------------------------------------------------------------------
    # Vendor 5: New vendor in initial review
    # ------------------------------------------------------------------
    grm = Vendor(
        id="v-gremlin",
        name="Gremlin",
        domain="gremlin.com",
        description="Chaos engineering platform. Under initial evaluation — no access granted yet.",
        owner="Platform Engineering",
        stage=LifecycleStage.INITIAL_REVIEW,
        monitoring_tier=MonitoringTier.MEDIUM,
        data_sensitivity_tier=DataSensitivityTier.NONE,
        nda_signed=False,
        notes="Initial OSINT scan queued.",
    )
    db.upsert_vendor(grm)

    # ------------------------------------------------------------------
    # Event: Salesforce DPA lapsing — requires full review
    # ------------------------------------------------------------------
    db.insert_event(Event(
        id="e-sf-dpa",
        vendor_id=sf.id,
        event_type=EventType.DPA_LAPSED,
        title="DPA renewal required — Salesforce",
        detail="DPA expires 2025-11-15. Legal + Privacy team to initiate renewal. "
               "Vendor still operational; data processing continues under existing terms until expiry.",
        occurred_at=datetime.utcnow() - timedelta(days=2),
        logged_by="system",
        review_required=True,
        review_completed=False,
    ))

    print("✓ Seed data loaded.")
    print(f"  Vendors:      5")
    print(f"  Integrations: 5")
    print(f"  Signals:      3")
    print(f"  Attestations: 3")
    print(f"  Events:       1")


if __name__ == "__main__":
    seed()
