from uuid import uuid4
from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from core import db
from core.auth import User, get_current_user

router = APIRouter()
Level = Literal["low","medium","high","critical"]
Status = Literal["open","in_progress","pending_validation","closed"]

def init_findings():
    with db.get_conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS supplier_findings (
        id TEXT PRIMARY KEY, user_id TEXT NOT NULL, vendor_id TEXT NOT NULL,
        title TEXT NOT NULL, severity TEXT NOT NULL, evidence TEXT NOT NULL,
        owner TEXT NOT NULL, due_date TEXT NOT NULL, status TEXT NOT NULL,
        route TEXT NOT NULL, validation TEXT NOT NULL)""")

class Finding(BaseModel):
    vendor_id: str
    title: str = Field(min_length=1)
    severity: Level
    evidence: str = Field(min_length=1)
    owner: str = Field(min_length=1)
    due_date: date
    route: Literal["Security","Privacy","Legal"] = "Security"

class Update(BaseModel):
    status: Status
    validation: str = ""

@router.post("")
def create(body: Finding, user: User = Depends(get_current_user)):
    if not db.get_vendor(body.vendor_id,user_id=user.id):
        raise HTTPException(404,"Supplier not found")
    init_findings()
    fid=str(uuid4())
    with db.get_conn() as c:
        c.execute("INSERT INTO supplier_findings VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (fid,user.id,body.vendor_id,body.title,body.severity,body.evidence,body.owner,
        body.due_date.isoformat(),"open",body.route,""))
    return {"id":fid}

@router.patch("/{fid}")
def update(fid: str, body: Update, user: User = Depends(get_current_user)):
    init_findings()
    if body.status=="closed" and not body.validation.strip():
        raise HTTPException(422,"Closure validation required")
    with db.get_conn() as c:
        result=c.execute("UPDATE supplier_findings SET status=?,validation=? WHERE id=? AND user_id=?",
        (body.status,body.validation,fid,user.id))
        if not result.rowcount:
            raise HTTPException(404,"Finding not found")
    return {"status":"saved"}

@router.get("")
def listing(user: User = Depends(get_current_user)):
    init_findings()
    vendors={v.id:v.name for v in db.list_vendors(user_id=user.id)}
    with db.get_conn() as c:
        rows=c.execute("SELECT * FROM supplier_findings WHERE user_id=?",(user.id,)).fetchall()
    findings=[dict(r) for r in rows if r["vendor_id"] in vendors]
    for f in findings:
        f.pop("user_id",None)
        f["vendor_name"]=vendors[f["vendor_id"]]
        f["escalation_required"]=f["severity"] in ("high","critical") or f["route"]=="Privacy"
        f["overdue"]=f["status"]!="closed" and f["due_date"]<date.today().isoformat()
    active=[f for f in findings if f["status"]!="closed"]
    return {"findings":findings,"open":len(active),"overdue":sum(f["overdue"] for f in active),
    "high_critical_suppliers":len({f["vendor_id"] for f in active if f["severity"] in ("high","critical")}),
    "by_severity":{s:sum(f["severity"]==s for f in active) for s in ("critical","high","medium","low")}}
