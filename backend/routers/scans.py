from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Optional
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from core import db

router = APIRouter()


def _do_scan(vendor_id: str):
    vendor = db.get_vendor(vendor_id)
    if vendor:
        from collectors.runner import run_scan
        run_scan(vendor, force=True)


@router.post("/{vendor_id}")
def trigger_scan(vendor_id: str, background_tasks: BackgroundTasks):
    vendor = db.get_vendor(vendor_id)
    if not vendor:
        raise HTTPException(status_code=404, detail="Vendor not found")
    if not vendor.domain:
        raise HTTPException(status_code=400, detail="Vendor has no domain configured")
    background_tasks.add_task(_do_scan, vendor_id)
    return {"status": "scan_started", "vendor": vendor.name}
