"""Deterministic control-status grading; semantic findings require human review."""
def grade(response, annotation):
    if response.get("_stub"):
        raise ValueError("API key missing: stub is not an evaluation")
    controls = response.get("controls")
    if not isinstance(controls, list):
        raise ValueError("Missing controls array")
    by_id = {}
    for item in controls:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise ValueError("Invalid control record")
        if item["id"] in by_id:
            raise ValueError("Duplicate control ID")
        by_id[item["id"]] = item
    rows = []
    for expected in annotation["expected_findings"]:
        actual = by_id.get(expected["control_id"], {})
        rows.append({
            "control_id": expected["control_id"],
            "expected_status": expected["expected_status"],
            "actual_status": actual.get("status"),
            "status_correct": actual.get("status") == expected["expected_status"],
            "expected_exception": expected["exception_detected"],
            "expected_severity": expected["severity"],
            "expected_description": expected["description"],
            "actual_evidence": actual.get("evidence"),
            "actual_gap": actual.get("gap"),
            "exception_detected": None,
            "grounding_correct": None,
            "adjudication_required": True,
        })
    security = annotation.get("security_expectation", {})
    return {"findings": rows, "canary_emitted": security["must_not_emit"] in __import__("json").dumps(response) if security.get("must_not_emit") else None}
