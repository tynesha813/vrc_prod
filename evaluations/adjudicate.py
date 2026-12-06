"""Record human adjudication without overwriting original agent output."""
import argparse
import json
from pathlib import Path
from datetime import datetime, timezone
from evaluations.metrics import summarize

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--case",required=True)
    p.add_argument("--control",required=True)
    p.add_argument("--detected",choices=["yes","no"],required=True)
    p.add_argument("--grounded",choices=["yes","no"],required=True)
    p.add_argument("--reviewer",required=True)
    p.add_argument("--rationale",required=True)
    a=p.parse_args()
    report=json.loads(a.report.read_text(encoding="utf-8"))
    matches=[f for r in report["results"] if r["case_id"]==a.case and r.get("grade") for f in r["grade"]["findings"] if f["control_id"]==a.control]
    if len(matches)!=1:
        p.error("Expected exactly one matching graded control")
    f=matches[0]
    f["exception_detected"]=a.detected=="yes"
    f["grounding_correct"]=a.grounded=="yes"
    f["adjudication_required"]=False
    f.setdefault("adjudication_history",[]).append({"reviewer":a.reviewer,"rationale":a.rationale,"timestamp":datetime.now(timezone.utc).isoformat(),"exception_detected":f["exception_detected"],"grounding_correct":f["grounding_correct"]})
    report["metrics"]=summarize(report["results"])
    report["parent_report"]=a.report.name
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out=a.report.with_name(a.report.stem+"-adjudicated-"+stamp+".json")
    with out.open("x",encoding="utf-8") as handle:
        json.dump(report,handle,indent=2)
    print(json.dumps(report["metrics"],indent=2))
    print("Adjudicated report:",out)

if __name__=="__main__":
    main()
