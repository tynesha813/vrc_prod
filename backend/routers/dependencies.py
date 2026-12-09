from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from core import db
from core.auth import User, get_current_user

router = APIRouter()

def init_dependencies():
    with db.get_conn() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS supplier_dependencies (
            user_id TEXT NOT NULL, vendor_id TEXT NOT NULL,
            provider TEXT NOT NULL, service TEXT NOT NULL,
            alternative TEXT NOT NULL, evidence TEXT NOT NULL,
            PRIMARY KEY(user_id,vendor_id,provider,service)
        )""")

class Dependency(BaseModel):
    vendor_id: str
    provider: str
    service: str
    alternative: str = "unknown"
    evidence: str = ""

@router.post("")
def save_dependency(body: Dependency, user: User = Depends(get_current_user)):
    if not db.get_vendor(body.vendor_id, user_id=user.id):
        raise HTTPException(404, "Supplier not found")
    if body.alternative not in ("unknown","available","not validated","none"):
        raise HTTPException(422, "Invalid alternative status")
    if not body.provider.strip() or not body.service.strip():
        raise HTTPException(422, "Provider and service required")
    init_dependencies()
    with db.get_conn() as conn:
        conn.execute("INSERT OR REPLACE INTO supplier_dependencies VALUES (?,?,?,?,?,?)",
            (user.id,body.vendor_id,body.provider.strip(),body.service.strip(),body.alternative,body.evidence))
    return {"status":"saved"}

@router.get("")
def list_dependencies(user: User = Depends(get_current_user)):
    init_dependencies()
    vendors = {v.id:v for v in db.list_vendors(user_id=user.id)}
    with db.get_conn() as conn:
        rows = conn.execute("SELECT * FROM supplier_dependencies WHERE user_id=?", (user.id,)).fetchall()
    groups = {}
    for r in rows:
        if r["vendor_id"] not in vendors:
            continue
        v = vendors[r["vendor_id"]]
        g = groups.setdefault(r["provider"], {"provider":r["provider"],"relationships":[]})
        g["relationships"].append({"vendor_id":v.id,"vendor_name":v.name,
            "monitoring_tier":v.monitoring_tier.value,"service":r["service"],
            "alternative":r["alternative"],"evidence":r["evidence"]})
    for g in groups.values():
        g["supplier_count"] = len({r["vendor_id"] for r in g["relationships"]})
        g["concentration_pct"] = round(100*g["supplier_count"]/max(1,len(vendors)),1)
        g["unvalidated_alternative_count"] = len({r["vendor_id"] for r in g["relationships"] if r["alternative"]!="available"})
    return {"supplier_count":len(vendors),"providers":sorted(groups.values(),key=lambda g:-g["supplier_count"])}
