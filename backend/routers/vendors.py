from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core import db
from core.auth import User, get_current_user
from core.models import (
    Vendor, MonitoringTier, DataSensitivityTier, LifecycleStage
)

router = APIRouter()


def _sanitize_domain(domain: str) -> str:
    domain = domain.strip()
    if domain.startswith("https://"):
        domain = domain[len("https://"):]
    elif domain.startswith("http://"):
        domain = domain[len("http://"):]
    return domain.rstrip("/")


class VendorCreate(BaseModel):
    name: str
    domain: Optional[str] = ""
    description: Optional[str] = ""
    owner: Optional[str] = ""
    stage: Optional[str] = "initial_review"
    monitoring_tier: Optional[str] = "medium"
    data_sensitivity_tier: Optional[str] = "none"
    is_ai_vendor: Optional[bool] = False
    ai_use_cases: Optional[list] = []
    ai_trains_on_our_data: Optional[bool] = None
    ai_model_type: Optional[str] = ""
    nda_signed: Optional[bool] = False
    dpa_on_file: Optional[bool] = False
    contract_expiry: Optional[str] = None
    notes: Optional[str] = ""


class VendorUpdate(VendorCreate):
    name: Optional[str] = None


def _vendor_dict(v: Vendor, include_counts: bool = True) -> dict:
    d = {
        "id": v.id,
        "name": v.name,
        "domain": v.domain,
        "description": v.description,
        "owner": v.owner,
        "stage": v.stage.value,
        "monitoring_tier": v.monitoring_tier.value,
        "data_sensitivity_tier": v.data_sensitivity_tier.value,
        "is_ai_vendor": v.is_ai_vendor,
        "ai_use_cases": v.ai_use_cases,
        "ai_trains_on_our_data": v.ai_trains_on_our_data,
        "ai_model_type": v.ai_model_type,
        "created_at": v.created_at.isoformat() if v.created_at else None,
        "onboarded_at": v.onboarded_at.isoformat() if v.onboarded_at else None,
        "last_reviewed_at": v.last_reviewed_at.isoformat() if v.last_reviewed_at else None,
        "contract_expiry": v.contract_expiry.isoformat() if v.contract_expiry else None,
        "dpa_on_file": v.dpa_on_file,
        "dpa_expiry": v.dpa_expiry.isoformat() if v.dpa_expiry else None,
        "nda_signed": v.nda_signed,
        "notes": v.notes,
        "scan_frequency_days": v.monitoring_scan_frequency_days(),
        "uar_frequency_days": v.uar_frequency_days(),
        "requires_dpa": v.requires_dpa(),
        "requires_deletion_sla": v.requires_deletion_sla(),
    }
    if include_counts:
        signals = db.get_signals(vendor_id=v.id, reviewed=False, user_id=v.user_id)
        d["open_signals"] = {
            "urgent":       sum(1 for s in signals if s.severity.value == "urgent"),
            "review":       sum(1 for s in signals if s.severity.value == "review"),
            "informational":sum(1 for s in signals if s.severity.value == "informational"),
        }
    return d


@router.get("")
def list_vendors(stage: Optional[str] = None, current_user: User = Depends(get_current_user)):
    vendors = db.list_vendors(stage=stage, user_id=current_user.id)
    return [_vendor_dict(v) for v in vendors]


@router.get("/{vendor_id}")
def get_vendor(vendor_id: str, current_user: User = Depends(get_current_user)):
    vendor = db.get_vendor(vendor_id, user_id=current_user.id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")
    d = _vendor_dict(vendor, include_counts=False)
    d["integrations"] = [
        {
            "id": i.id, "system_name": i.system_name,
            "access_type": i.access_type.value, "scope": i.scope.value,
            "description": i.description, "is_admin": i.is_admin,
            "snapshot_date": i.snapshot_date.isoformat() if i.snapshot_date else None,
            "baseline_locked": i.baseline_locked, "notes": i.notes,
        }
        for i in db.get_integrations(vendor_id, user_id=current_user.id)
    ]
    d["signals"] = [
        {
            "id": s.id, "signal_type": s.signal_type.value,
            "severity": s.severity.value, "title": s.title,
            "detail": s.detail, "source": s.source,
            "detected_at": s.detected_at.isoformat() if s.detected_at else None,
            "reviewed": s.reviewed, "reviewed_by": s.reviewed_by,
            "resolution": s.resolution, "triggers_full_review": s.triggers_full_review,
        }
        for s in db.get_signals(vendor_id=vendor_id, user_id=current_user.id)
    ]
    d["attestations"] = [
        {
            "id": a.id, "attestation_type": a.attestation_type.value,
            "confirmed": a.confirmed,
            "confirmed_at": a.confirmed_at.isoformat() if a.confirmed_at else None,
            "confirmed_by": a.confirmed_by,
            "due_date": a.due_date.isoformat() if a.due_date else None,
            "expiry_date": a.expiry_date.isoformat() if a.expiry_date else None,
            "evidence_ref": a.evidence_ref, "notes": a.notes,
            "is_overdue": a.is_overdue(),
            "is_expiring_soon": a.is_expiring_soon(),
        }
        for a in db.get_attestations(vendor_id, user_id=current_user.id)
    ]
    d["events"] = [
        {
            "id": e.id, "event_type": e.event_type.value,
            "title": e.title, "detail": e.detail,
            "occurred_at": e.occurred_at.isoformat() if e.occurred_at else None,
            "logged_by": e.logged_by, "review_required": e.review_required,
            "review_completed": e.review_completed,
            "review_completed_by": e.review_completed_by,
            "outcome": e.outcome,
        }
        for e in db.get_events(vendor_id=vendor_id, user_id=current_user.id)
    ]
    return d


@router.post("", status_code=201)
def create_vendor(body: VendorCreate, current_user: User = Depends(get_current_user)):
    vendor = Vendor(
        user_id=current_user.id,
        name=body.name,
        domain=_sanitize_domain(body.domain or ""),
        description=body.description or "",
        owner=body.owner or "",
        stage=LifecycleStage(body.stage or "initial_review"),
        monitoring_tier=MonitoringTier(body.monitoring_tier or "medium"),
        data_sensitivity_tier=DataSensitivityTier(body.data_sensitivity_tier or "none"),
        is_ai_vendor=body.is_ai_vendor or False,
        ai_use_cases=body.ai_use_cases or [],
        ai_trains_on_our_data=body.ai_trains_on_our_data,
        ai_model_type=body.ai_model_type or "",
        nda_signed=body.nda_signed or False,
        dpa_on_file=body.dpa_on_file or False,
        notes=body.notes or "",
    )
    if body.contract_expiry:
        try:
            vendor.contract_expiry = datetime.fromisoformat(body.contract_expiry)
        except Exception:
            pass
    db.upsert_vendor(vendor)
    return _vendor_dict(vendor)


@router.patch("/{vendor_id}")
def update_vendor(vendor_id: str, body: VendorUpdate, current_user: User = Depends(get_current_user)):
    vendor = db.get_vendor(vendor_id, user_id=current_user.id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")
    if body.name is not None:            vendor.name = body.name
    if body.domain is not None:          vendor.domain = _sanitize_domain(body.domain)
    if body.description is not None:     vendor.description = body.description
    if body.owner is not None:           vendor.owner = body.owner
    if body.notes is not None:           vendor.notes = body.notes
    if body.nda_signed is not None:      vendor.nda_signed = body.nda_signed
    if body.dpa_on_file is not None:     vendor.dpa_on_file = body.dpa_on_file
    if body.is_ai_vendor is not None:    vendor.is_ai_vendor = body.is_ai_vendor
    if body.ai_use_cases is not None:    vendor.ai_use_cases = body.ai_use_cases
    if body.ai_model_type is not None:   vendor.ai_model_type = body.ai_model_type
    if body.stage is not None:
        vendor.stage = LifecycleStage(body.stage)
    if body.monitoring_tier is not None:
        vendor.monitoring_tier = MonitoringTier(body.monitoring_tier)
    if body.data_sensitivity_tier is not None:
        vendor.data_sensitivity_tier = DataSensitivityTier(body.data_sensitivity_tier)
    if body.contract_expiry is not None:
        try:
            vendor.contract_expiry = datetime.fromisoformat(body.contract_expiry)
        except Exception:
            pass
    db.upsert_vendor(vendor)
    return _vendor_dict(vendor)


@router.delete("/{vendor_id}", status_code=204)
def delete_vendor(vendor_id: str, current_user: User = Depends(get_current_user)):
    vendor = db.get_vendor(vendor_id, user_id=current_user.id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")
    from core.db import get_conn
    with get_conn() as conn:
        conn.execute("DELETE FROM vendors WHERE id=? AND user_id=?", (vendor_id, current_user.id))
        conn.execute("DELETE FROM signals WHERE vendor_id=?", (vendor_id,))
        conn.execute("DELETE FROM vendor_integrations WHERE vendor_id=?", (vendor_id,))
        conn.execute("DELETE FROM attestations WHERE vendor_id=?", (vendor_id,))
        conn.execute("DELETE FROM events WHERE vendor_id=?", (vendor_id,))
