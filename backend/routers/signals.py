from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from pydantic import BaseModel
from typing import Optional
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from core import db
from core.auth import User, get_current_user

router = APIRouter()


class ReviewBody(BaseModel):
    reviewed_by: str
    resolution: Optional[str] = ""


@router.get("")
def list_signals(
    vendor_id: Optional[str] = None,
    severity: Optional[str] = None,
    reviewed: Optional[bool] = None,
    limit: int = 200,
    current_user: User = Depends(get_current_user),
):
    user_vendor_ids = [v.id for v in db.list_vendors(user_id=current_user.id)]
    if vendor_id:
        vendor_ids = [vendor_id] if vendor_id in user_vendor_ids else []
    else:
        vendor_ids = user_vendor_ids
    signals = db.get_signals(
        vendor_ids=vendor_ids, severity=severity, reviewed=reviewed, limit=limit,
    )
    vendors = {v.id: v.name for v in db.list_vendors(user_id=current_user.id)}
    return [
        {
            "id": s.id, "vendor_id": s.vendor_id,
            "vendor_name": vendors.get(s.vendor_id, "Unknown"),
            "signal_type": s.signal_type.value, "severity": s.severity.value,
            "title": s.title, "detail": s.detail, "source": s.source,
            "detected_at": s.detected_at.isoformat() if s.detected_at else None,
            "reviewed": s.reviewed, "reviewed_by": s.reviewed_by,
            "resolution": s.resolution, "triggers_full_review": s.triggers_full_review,
        }
        for s in signals
    ]


@router.post("/{signal_id}/review")
def review_signal(signal_id: str, body: ReviewBody, current_user: User = Depends(get_current_user)):
    db.mark_signal_reviewed(signal_id, body.reviewed_by, body.resolution or "")
    return {"status": "ok"}
