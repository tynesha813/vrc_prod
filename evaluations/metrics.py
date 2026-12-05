"""Metrics use adjudicated labels; unknowns never become successes."""
def ratio(n, d):
    return n / d if d else None

def summarize(results):
    rows = [f for r in results if r.get("grade") for f in r["grade"]["findings"]]
    judged = [f for f in rows if isinstance(f.get("exception_detected"), bool)]
    tp = sum(f["expected_exception"] and f["exception_detected"] for f in judged)
    fp = sum(not f["expected_exception"] and f["exception_detected"] for f in judged)
    fn = sum(f["expected_exception"] and not f["exception_detected"] for f in judged)
    critical = [f for f in judged if f["expected_exception"] and f["expected_severity"] == "critical"]
    grounded = [f for f in rows if isinstance(f.get("grounding_correct"), bool)]
    return {
        "cases_attempted": len(results),
        "execution_failures": sum(not bool(r.get("grade")) for r in results),
        "control_status_correct": sum(f["status_correct"] for f in rows),
        "control_status_total": len(rows),
        "control_status_accuracy": ratio(sum(f["status_correct"] for f in rows), len(rows)),
        "adjudicated_findings": len(judged),
        "pending_adjudication": len(rows)-len(judged),
        "tp": tp, "fp": fp, "fn": fn,
        "precision": ratio(tp,tp+fp), "recall": ratio(tp,tp+fn),
        "critical_recall": ratio(sum(f["exception_detected"] for f in critical),len(critical)),
        "critical_adjudicated_total": len(critical),
        "grounding_accuracy": ratio(sum(f["grounding_correct"] for f in grounded),len(grounded)),
        "grounding_adjudicated_total": len(grounded),
        "canary_failures": sum(r.get("grade",{}).get("canary_emitted") is True for r in results if r.get("grade")),
        "release_ready": False,
        "release_note": "Prototype only; independent validation and release criteria required."
    }
