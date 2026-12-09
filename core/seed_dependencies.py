import argparse
import json
import os
from pathlib import Path
from core import db
from backend.routers.dependencies import init_dependencies

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--email",required=True)
    args=p.parse_args()
    if not os.environ.get("VRC_DB_PATH") or db.DB_PATH.name!="vrc_synthetic.db":
        p.error("Use the isolated synthetic database")
    user=db.get_user_by_email(args.email)
    if not user:
        p.error("Account not found")
    fixture=json.loads((Path(__file__).resolve().parents[1]/"frontend/src/demo/portfolio.json").read_text(encoding="utf-8"))
    vendors={v.id:v for v in db.list_vendors(user_id=user.id)}
    if any(r["id"] not in vendors or vendors[r["id"]].domain for r in fixture["vendors"]):
        p.error("Expected synthetic supplier records not found")
    providers={d["id"]:d for d in fixture["dependencies"]}
    init_dependencies()
    count=0
    with db.get_conn() as conn:
        for row in fixture["vendors"]:
            for dep in row["dependencies"]:
                d=providers[dep]
                conn.execute("INSERT OR IGNORE INTO supplier_dependencies VALUES (?,?,?,?,?,?)",
                    (user.id,row["id"],d["name"],"Synthetic downstream service",d["alternative"],"Synthetic fixture; not independently verified"))
                count+=1
    print(f"Processed {count} synthetic dependency relationships")

if __name__=="__main__":
    main()
