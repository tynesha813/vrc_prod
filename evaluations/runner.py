"""Run the existing agent without changing production behavior."""
import argparse
import asyncio
import hashlib
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from backend import agent
from evaluations.grader import grade
from evaluations.metrics import summarize

ROOT = Path(__file__).resolve().parent

def load_cases(split):
    evidence = json.loads((ROOT/"datasets"/split/"cases.json").read_text())
    truth = json.loads((ROOT/"ground_truth"/split/"cases.json").read_text())
    if split == "development":
        first = json.loads((ROOT/"ground_truth"/split/"EVAL-001.json").read_text())
        truth.insert(0, first)
        evidence.insert(0, {"test_case_id":"EVAL-001","vendor_name":first["vendor_name"],"doc_type":first["doc_type"],"document":(ROOT/"datasets"/split/"EVAL-001.txt").read_text()})
    labels = {x["test_case_id"]:x for x in truth}
    if len(labels)!=len(truth) or len({x["test_case_id"] for x in evidence})!=len(evidence) or set(labels)!={x["test_case_id"] for x in evidence}:
        raise ValueError("Dataset IDs missing or duplicated")
    return [(x,labels[x["test_case_id"]]) for x in evidence]

async def run(args):
    if not agent.ANTHROPIC_API_KEY:
        raise SystemExit("Set ANTHROPIC_API_KEY locally; never commit it.")
    cases = load_cases(args.split)
    if args.case:
        cases = [pair for pair in cases if pair[0]["test_case_id"] == args.case]
    if not cases:
        raise SystemExit("No matching cases")
    if not args.allow_provisional and any(t.get("annotation_status")!="assessor_approved" for _,t in cases):
        raise SystemExit("Unapproved labels: validate first or explicitly use --allow-provisional for exploratory testing.")
    results=[]
    for evidence,truth in cases:
        start=time.monotonic()
        row={"case_id":evidence["test_case_id"],"annotation_status":truth.get("annotation_status")}
        try:
            response=await agent.review_document(evidence["vendor_name"],evidence["doc_type"],evidence["document"].encode(),"synthetic.txt")
            row["response"]=response
            row["grade"]=grade(response,truth)
        except Exception as exc:
            row["error_type"]=type(exc).__name__
        row["latency_seconds"]=round(time.monotonic()-start,3)
        results.append(row)
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report={"split":args.split,"model":agent.CLAUDE_MODEL,"prompt_sha256":hashlib.sha256(agent.SYSTEM_PROMPT.encode()).hexdigest(),"agent_source_sha256":hashlib.sha256(Path(agent.__file__).read_bytes()).hexdigest(),"git_revision":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),"results":results,"metrics":summarize(results)}
    output=ROOT/"results"/(stamp+".json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report,indent=2))
    print(json.dumps(report["metrics"],indent=2))
    print("Local report:",output)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--split",choices=["development","held_out"],default="development")
    parser.add_argument("--case")
    parser.add_argument("--allow-provisional",action="store_true")
    asyncio.run(run(parser.parse_args()))
