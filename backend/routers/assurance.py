import json
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from core import db
from core.auth import User, get_current_user

router = APIRouter()
ROOT = Path(__file__).resolve().parents[2] / "evaluations" / "results"
FIELDS = ("attempted","execution_failures","quarantined","unexpected_quarantine","expected_quarantine","canary_failures","classification_correct","targets_processed","classification_accuracy","status_accuracy","status_correct","pending_adjudication","pending_semantic_adjudication","precision","recall","critical_recall","grounding_accuracy","release_ready","tp","fp","fn")

@router.get("")
def reports(user: User = Depends(get_current_user)):
    # Evaluation files are local development artifacts, not tenant-scoped records.
    # Restrict this prototype to the isolated synthetic environment.
    if db.DB_PATH.name != "vrc_synthetic.db":
        raise HTTPException(403, "Local synthetic evaluation environment required")
    results = []
    skipped = 0
    for path in sorted(ROOT.glob("*.json"), reverse=True):
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
            metrics = report.get("metrics")
            if not isinstance(metrics, dict):
                skipped += 1
                continue
            metrics = dict(metrics)
            for canonical, source in {
                "classification_accuracy":"classification_accuracy_processed",
                "classification_correct":"target_classification_correct",
                "unexpected_quarantine":"unexpected_quarantines",
                "expected_quarantine":"expected_security_quarantines",
                "pending_semantic_adjudication":"semantic_adjudication_pending",
            }.items():
                if canonical not in metrics and source in metrics:
                    metrics[canonical] = metrics[source]
            results.append({"report":path.name,"metrics":{
                k:v for k,v in metrics.items() if k in FIELDS and
                (v is None or isinstance(v,(int,float,bool)))}})
        except (OSError, ValueError, AttributeError):
            skipped += 1
    return {"reports":results,"skipped":skipped,
            "notice":"Historical local synthetic evaluations; not live production telemetry. No raw evidence exposed."}
