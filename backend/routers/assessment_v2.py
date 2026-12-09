import asyncio
import json
from uuid import uuid4
from datetime import date, datetime, timezone
from backend.routers.findings import init_findings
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
        result = await asyncio.wait_for(review_text_v2(body.source,supplier_criticality=body.supplier_criticality,data_sensitivity=v.data_sensitivity_tier.value),180)
        if not result.get('quarantine'):
            aid = str(uuid4())
            init_reviews()
            with db.get_conn() as conn:
                conn.execute('INSERT INTO assessment_reviews VALUES (?,?,?,?,?,?,?)', (aid,user.id,vendor_id,json.dumps(result),body.source,'draft',''))
            result['assessment_id'] = aid
        return result
    except Exception:
        raise HTTPException(502,"Assessment failed; verify API key and backend connectivity") from None

def init_reviews():
    with db.get_conn() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS assessment_reviews (
        id TEXT PRIMARY KEY,user_id TEXT NOT NULL,vendor_id TEXT NOT NULL,
        original TEXT NOT NULL,source TEXT NOT NULL,status TEXT NOT NULL,final TEXT NOT NULL)""")

class Disposition(BaseModel):
    control_id: str
    action: Literal["validate","override","reject","observation"]
    severity: Literal["low","medium","high","critical"] = "medium"
    comments: str = Field(default="",max_length=10000)
    owner: str = Field(default="Supplier owner",min_length=1)
    due_date: date

class Submission(BaseModel):
    decisions: list[Disposition]

@router.post("/{vendor_id}/{aid}/submit")
def submit(vendor_id: str, aid: str, body: Submission,user:User=Depends(get_current_user)):
    if db.DB_PATH.name!="vrc_synthetic.db" or not db.get_vendor(vendor_id,user_id=user.id):
        raise HTTPException(404,"Supplier unavailable")
    init_reviews()
    init_findings()
    with db.get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("SELECT * FROM assessment_reviews WHERE id=? AND user_id=? AND vendor_id=?",(aid,user.id,vendor_id)).fetchone()
        if not row:
            raise HTTPException(404,"Assessment not found")
        if row["status"]=="submitted":
            return json.loads(row["final"])
        original=json.loads(row["original"])
        proposed={x["control_id"]:x["decision"] for x in original["decisions"] if x["decision"]["finding_present"] is True}
        evidence={x["control_id"]:x for x in original["evidence"]}
        if len(body.decisions)!=len(proposed) or set(x.control_id for x in body.decisions)!=set(proposed):
            raise HTTPException(422,"Disposition required for every proposed finding")
        ids=[]
        for item in body.decisions:
            d=proposed[item.control_id]
            if item.action!="validate" and not item.comments.strip():
                raise HTTPException(422,"Rationale required for changed decisions")
            if item.action not in ("validate","override"):
                continue
            severity=d.get("finding_severity") if item.action=="validate" else item.severity
            if severity not in ("low","medium","high","critical"):
                raise HTTPException(422,"Select override severity")
            routes=d.get("routes") or []
            route=next((r for r in routes if r in ("Security","Privacy","Legal")),"Security")
            fid=str(uuid4())
            quote=evidence[item.control_id].get("quote") or ""
            detail=quote+"\nAssessor rationale: "+item.comments+"\nEscalation indicators: "+", ".join(routes)+"\nAssessment: "+aid
            conn.execute("INSERT INTO supplier_findings VALUES (?,?,?,?,?,?,?,?,?,?,?)",(fid,user.id,vendor_id,item.control_id+" — supplier control finding",severity,detail,item.owner,item.due_date.isoformat(),"open",route,""))
            ids.append(fid)
        final={"status":"submitted","finding_ids":ids,"decisions":[x.model_dump(mode="json") for x in body.decisions],"submitted_at":datetime.now(timezone.utc).isoformat()}
        conn.execute("UPDATE assessment_reviews SET status='submitted',final=? WHERE id=?",(json.dumps(final),aid))
        return final
