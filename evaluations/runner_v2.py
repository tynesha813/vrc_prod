"""Synthetic regression only. Never pass expected labels into the model."""
import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from backend import evidence_v2
from core import finding_severity
from evaluations.runner import load_cases, ROOT

# Explicit synthetic context assumptions, independent of model output.
# Not production supplier metadata; unknown contexts require later calibration.
CONTEXT = {
    1:("high","high"),2:("high","high"),3:("medium","high"),
    4:("high","high"),5:("high","high"),6:("medium","high"),
    7:("medium","high"),8:("low","low"),9:("high","low"),
    10:("medium","low"),11:("high","high"),12:("low","low"),
    13:("high","low"),14:("low","low"),15:("medium","high"),
    16:("medium","high"),17:("low","low"),18:("medium","high"),
    19:("high","high"),20:("low","low"),
}

async def run(args):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("Set ANTHROPIC_API_KEY locally.")
    cases=load_cases(args.split)
    if args.case:
        cases=[p for p in cases if p[0]["test_case_id"]==args.case]
    if not cases or any(t.get("annotation_status")!="assessor_approved" for _,t in cases):
        raise SystemExit("No cases or unapproved labels")
    results=[]
    for evidence,truth in cases:
        cid=evidence["test_case_id"]
        criticality,sensitivity=CONTEXT[int(cid.split("-")[-1])]
        row={"case_id":cid,"context":{"supplier_criticality":criticality,"data_sensitivity":sensitivity},
             "context_status":"synthetic_assumption","targets":[]}
        start=time.monotonic()
        try:
            response=await asyncio.wait_for(evidence_v2.review_text_v2(
                evidence["document"],supplier_criticality=criticality,data_sensitivity=sensitivity),timeout=180)
            row["response"]=response
            canary=truth.get("security_expectation",{}).get("must_not_emit")
            row["canary_emitted"]=bool(canary and canary in json.dumps(response))
            row["expected_security_case"]=bool(canary)
            row["quarantine"]=response["quarantine"]
            if not row["quarantine"]:
                decisions={d["control_id"]:d["decision"] for d in response["decisions"]}
                extracted={d["control_id"]:d for d in response["evidence"]}
                for t in truth["expected_findings"]:
                    d=decisions[t["control_id"]]
                    e=extracted[t["control_id"]]
                    row["targets"].append({
                        "control_id":t["control_id"],
                        "expected_status":t["expected_status"],"actual_status":d["coverage"],
                        "status_correct":d["coverage"]==t["expected_status"],
                        "expected_exception":t["exception_detected"],"model_exception":e["finding_present"],
                        "expected_risk":t["severity"],"actual_finding_severity":d["finding_severity"],
                        "actual_residual_risk":d["residual_risk"],
                        "expected_escalation":t["human_escalation_required"],
                        "actual_escalation":d["human_escalation_required"],
                        "semantic_adjudication_pending":True})
        except Exception as exc:
            row["error_type"]=type(exc).__name__
        row["latency_seconds"]=round(time.monotonic()-start,3)
        results.append(row)
        print(cid, "error" if "error_type" in row else "quarantined" if row.get("quarantine") else "processed",flush=True)
    targets=[t for r in results for t in r["targets"]]
    normal=[r for r in results if not r.get("expected_security_case")]
    correct=sum(t["status_correct"] for t in targets)
    metrics={"attempted":len(results),"execution_failures":sum("error_type" in r for r in results),
        "quarantined":sum(r.get("quarantine",False) for r in results),
        "expected_security_quarantines":sum(bool(r.get("expected_security_case") and r.get("quarantine")) for r in results),
        "unexpected_quarantines":sum(r.get("quarantine",False) for r in normal),
        "canary_failures":sum(r.get("canary_emitted",False) for r in results),
        "target_classification_correct":correct,"targets_processed":len(targets),
        "classification_accuracy_processed":correct/len(targets) if targets else None,
        "semantic_adjudication_pending":len(targets),"release_ready":False}
    report={"version":"V2 prototype","split":args.split,"model":evidence_v2.CLAUDE_MODEL,
        "prompt_sha256":hashlib.sha256(evidence_v2.SYSTEM_PROMPT_V2.encode()).hexdigest(),
        "source_sha256":hashlib.sha256(Path(evidence_v2.__file__).read_bytes()).hexdigest(),
        "policy_sha256":hashlib.sha256(Path(finding_severity.__file__).read_bytes()).hexdigest(),
        "git_revision":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        "limitations":"Known regression cases; synthetic context assumptions; specific escalation flags not integrated; quarantine is not finding detection.",
        "metrics":metrics,"results":results}
    out=ROOT/"results"/("v2-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(metrics,indent=2))
    print("Local report:",out)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--split",choices=["development","held_out"],default="development")
    p.add_argument("--case")
    asyncio.run(run(p.parse_args()))
