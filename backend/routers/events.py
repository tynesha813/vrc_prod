from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from core import db
from core.auth import User, get_current_user
from core.models import Event, EventType

router = APIRouter()


class EventCreate(BaseModel):
    vendor_id: str
    event_type: str
    title: str
    detail: Optional[str] = ""
    logged_by: Optional[str] = "manual"


class CloseEvent(BaseModel):
    completed_by: str
    outcome: str


@router.get("")
def list_events(
    vendor_id: Optional[str] = None,
    pending: bool = False,
    current_user: User = Depends(get_current_user),
):
    events = db.get_events(vendor_id=vendor_id, pending_review_only=pending, user_id=current_user.id)
    vendors = {v.id: v.name for v in db.list_vendors(user_id=current_user.id)}
    return [
        {
            "id": e.id, "vendor_id": e.vendor_id,
            "vendor_name": vendors.get(e.vendor_id, "Unknown"),
            "event_type": e.event_type.value, "title": e.title,
            "detail": e.detail,
            "occurred_at": e.occurred_at.isoformat() if e.occurred_at else None,
            "logged_by": e.logged_by, "review_required": e.review_required,
            "review_completed": e.review_completed,
            "review_completed_by": e.review_completed_by,
            "outcome": e.outcome,
        }
        for e in events
    ]


@router.post("", status_code=201)
def create_event(body: EventCreate, current_user: User = Depends(get_current_user)):
    vendor = db.get_vendor(body.vendor_id, user_id=current_user.id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")
    event = Event(
        user_id=current_user.id,
        vendor_id=body.vendor_id,
        event_type=EventType(body.event_type),
        title=body.title,
        detail=body.detail or "",
        logged_by=body.logged_by or "manual",
        review_required=True,
    )
    db.insert_event(event)
    return {"id": event.id, "status": "created"}


@router.post("/{event_id}/close")
def close_event(event_id: str, body: CloseEvent, current_user: User = Depends(get_current_user)):
    from core.db import get_conn
    with get_conn() as conn:
        conn.execute("""
            UPDATE events SET
                review_completed=1,
                review_completed_at=?,
                review_completed_by=?,
                outcome=?
            WHERE id=?
        """, (datetime.utcnow().isoformat(), body.completed_by, body.outcome, event_id))
    return {"status": "closed"}
