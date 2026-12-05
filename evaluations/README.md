# Agent Evaluation Lab — Sprint 1
Synthetic evidence only. Never commit customer reports, credentials or raw production results.
Baseline: backend/agent.py, Claude Sonnet 4.6, single Messages API call, 4000 output tokens, PDF bytes or text truncated to 50000 characters. Inputs: vendor name, document type, bytes, filename. Output: coverage score, 19 control statuses, evidence/gaps, findings and follow-up. JSON parsing is not schema validation. Missing API key returns a stub; exclude stubs from performance metrics.
Freeze the complete baseline code revision and request configuration before running. The prompt snapshot alone does not capture the entire request.
Development cases may guide prompt changes; held-out cases must not be used for tuning. Ground truth is provisional until independently reviewed. Never send annotations to the model.
Evaluate control status and exception detection separately. Count an exception as detected only if the specific weakness is identified, not merely a generic gap. Human adjudication is required for ambiguous free text. Report TP, FP, FN, precision, recall and critical recall with denominators; undefined metrics are N/A. Track failed requests separately and do not silently exclude them from release decisions. Severity and escalation are target labels, not currently structured baseline outputs.
No production changes in Sprint 1.
