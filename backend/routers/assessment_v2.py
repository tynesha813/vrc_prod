import asyncio
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from core import db
from core.auth import User, get_current_user
from backend.evidence_v2 import review_text_v2

router=APIRouter()
class Request(BaseModel):
    source: str = Field(min_length=1,max_length=50000)
    supplier_criticality: Literal["low","medium","high"]

@router.post("/{vendor_id}")
async def review(vendor_id:str, body:Request,user:User=Depends(get_current_user)):
    if db.DB_PATH.name!="vrc_synthetic.db":
        raise HTTPException(403,"Synthetic environment only")
    v=db.get_vendor(vendor_id,user_id=user.id)
    if not v or v.domain or not vendor_id.startswith("demo-"):
        raise HTTPException(404,"Synthetic supplier not found")
    if not body.source.startswith("SYNTHETIC ASSURANCE EVIDENCE"):
        raise HTTPException(422,"Synthetic evidence required")
    supplier_headers = [line.partition(":")[2].strip() for line in body.source.splitlines() if line.startswith("Supplier:")]
    if supplier_headers != [v.name.strip()]:
        raise HTTPException(422,"Evidence supplier does not match selected supplier")
    try:
        return await asyncio.wait_for(review_text_v2(body.source,supplier_criticality=body.supplier_criticality,data_sensitivity=v.data_sensitivity_tier.value),180)
    except Exception:
        raise HTTPException(502,"Assessment failed; verify API key and backend connectivity") from None
