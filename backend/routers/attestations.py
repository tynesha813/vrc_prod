from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from core import db
from core.auth import User, get_current_user
from core.models import Attestation, AttestationType

router = APIRouter()


class AttestationUpsert(BaseModel):
    vendor_id: str
    attestation_type: str
    confirmed: bool = False
    confirmed_by: Optional[str] = ""
    due_date: Optional[str] = None
    expiry_date: Optional[str] = None
    evidence_ref: Optional[str] = ""
    notes: Optional[str] = ""


class ConfirmAttestation(BaseModel):
    confirmed_by: str
    evidence_ref: Optional[str] = ""
    notes: Optional[str] = ""


def _parse_dt(v):
    if not v: return None
    try: return datetime.fromisoformat(v)
    except: return None


@router.get("")
def list_attestations(vendor_id: Optional[str] = None, current_user: User = Depends(get_current_user)):
    if vendor_id:
        return [
            {
                "id": a.id, "vendor_id": a.vendor_id,
                "attestation_type": a.attestation_type.value,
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
    return []


@router.post("", status_code=201)
def create_attestation(body: AttestationUpsert, current_user: User = Depends(get_current_user)):
    vendor = db.get_vendor(body.vendor_id, user_id=current_user.id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")
    a = Attestation(
        user_id=current_user.id,
        vendor_id=body.vendor_id,
        attestation_type=AttestationType(body.attestation_type),
        confirmed=body.confirmed,
        confirmed_by=body.confirmed_by or "",
        confirmed_at=datetime.utcnow() if body.confirmed else None,
        due_date=_parse_dt(body.due_date),
        expiry_date=_parse_dt(body.expiry_date),
        evidence_ref=body.evidence_ref or "",
        notes=body.notes or "",
    )
    db.upsert_attestation(a)
    return {"id": a.id, "status": "created"}


@router.post("/{attestation_id}/confirm")
def confirm_attestation(attestation_id: str, body: ConfirmAttestation, current_user: User = Depends(get_current_user)):
    attestations_by_id = None
    from core.db import get_conn
    with get_conn() as conn:
        conn.execute("""
            UPDATE attestations SET
                confirmed=1,
                confirmed_at=?,
                confirmed_by=?,
                evidence_ref=?,
                notes=?
            WHERE id=?
        """, (
            datetime.utcnow().isoformat(),
            body.confirmed_by,
            body.evidence_ref or "",
            body.notes or "",
            attestation_id,
        ))
    return {"status": "confirmed"}


@router.post("/review-doc")
async def review_document(
    vendor_id: str = Form(...),
    doc_type: str = Form(default="soc2"),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """
    Upload a SOC2, pentest summary, or trust portal document.
    The LLM agent reviews it against a control checklist and returns findings.
    """
    vendor = db.get_vendor(vendor_id, user_id=current_user.id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")

    content = await file.read()

    # Pass to agent
    from backend.agent import review_document as agent_review
    result = await agent_review(
        vendor_name=vendor.name,
        doc_type=doc_type,
        file_bytes=content,
        filename=file.filename or "document",
    )
    return result
