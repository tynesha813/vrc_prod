# Vendor Risk Center — Claude Code Context

## What this is

A practitioner-built TPRM (Third-Party Risk Management) platform. Not a competitor to Certa/Aravo/Lema — a focused implementation of the specific lifecycle and monitoring logic that matters for security-focused vendor risk programs.

The core thesis: traditional TPRM is calendar-driven (reassess annually) and artifact-driven (collect SOC2, check box). This tool is signal-driven and event-triggered. A full vendor review happens when something actually changed, not because a year passed.

---

## Architecture

### Stack
- **Backend**: FastAPI + Python 3.12, SQLite (via raw sqlite3, no ORM)
- **Frontend**: React 18 + Vite + Tailwind CSS
- **Scheduler**: APScheduler running inside FastAPI lifespan
- **Doc Review Agent**: Anthropic API (claude-sonnet-4-6)
- **Deploy**: Docker Compose + nginx on Ubuntu VPS

### Directory layout
```
vrc_prod/
├── core/                    # Data layer — shared by everything
│   ├── models.py            # All dataclasses: Vendor, Signal, VendorIntegration, Attestation, Event
│   ├── db.py                # SQLite CRUD — thin, explicit, no ORM
│   ├── severity_engine.py   # Signal severity from tier intersection
│   └── seed.py              # Example data for dev
├── collectors/
│   ├── osint.py             # Domain → security posture checks (DNS, SSL, DMARC, SPF, headers)
│   └── runner.py            # Translates OSINT CheckResults → Signal DB records
├── monitors/
│   └── access_drift.py      # Baseline snapshot diff → drift signals
├── backend/
│   ├── main.py              # FastAPI app entry, CORS, lifespan (scheduler start/stop)
│   ├── agent.py             # LLM document review (Anthropic API)
│   ├── scheduler.py         # APScheduler jobs: OSINT scans, attestation checks, drift checks
│   └── routers/
│       ├── vendors.py       # GET/POST/PATCH/DELETE /api/vendors
│       ├── signals.py       # GET /api/signals, POST /api/signals/{id}/review
│       ├── scans.py         # POST /api/scans/{vendor_id} (triggers background scan)
│       ├── events.py        # GET/POST /api/events, POST /api/events/{id}/close
│       └── attestations.py  # GET/POST /api/attestations, POST /api/attestations/review-doc
├── frontend/
│   └── src/
│       ├── api.js           # All fetch calls in one place — always update this when adding endpoints
│       ├── main.jsx         # App entry, routing, nav
│       ├── components/ui.jsx # Shared UI: Button, Modal, Field, Input, SeverityBadge, TierDot, etc.
│       └── pages/
│           ├── Dashboard.jsx    # Stats + signal queue + event summary
│           ├── Vendors.jsx      # Vendor table + add vendor modal
│           └── VendorDetail.jsx # Full vendor view with 5 tabs
├── config/
│   └── monitoring.yaml      # Cadence thresholds, required controls per tier — change here not in code
├── deploy/
│   ├── Dockerfile.backend
│   ├── Dockerfile.frontend
│   ├── nginx.conf           # Reverse proxy: /api/ → backend, / → frontend
│   ├── nginx-spa.conf       # SPA routing for frontend container
│   └── setup.sh             # One-command Ubuntu VPS setup
├── docker-compose.yml
└── requirements.txt
```

---

## Core domain model

### Two-tier risk model (most important concept)

Every vendor has TWO separate risk axes — not a single combined rating:

```python
monitoring_tier:       high | medium | low   # How closely do we watch this vendor?
data_sensitivity_tier: high | medium | low | none  # What's the blast radius if compromised?
```

**Why two tiers?** A deeply-integrated infra vendor with no PII (high monitoring, none data) is a different risk profile than a low-access SaaS tool with customer PII (low monitoring, high data). Collapsing these into one rating loses that distinction.

- `monitoring_tier` drives: OSINT scan frequency, UAR cadence, alert sensitivity
- `data_sensitivity_tier` drives: DPA requirement, deletion SLA, attestation cadence

### Signal severity is computed, not stored

Severity = f(signal_type, monitoring_tier, data_sensitivity_tier)

Never hardcode severity. Always call `severity_engine.compute_severity()`:

```python
from core.severity_engine import compute_severity, should_trigger_full_review
from core.models import SignalType

severity = compute_severity(
    signal_type=SignalType.DMARC_MISSING,
    monitoring_tier=vendor.monitoring_tier,
    data_sensitivity_tier=vendor.data_sensitivity_tier,
)
```

Examples:
- `DMARC_MISSING` + HIGH/HIGH → `REVIEW`
- `DMARC_MISSING` + LOW/NONE → `INFORMATIONAL`
- `BREACH_DISCLOSED` + any tiers → always `URGENT`
- `ADMIN_ACCESS_ADDED` + any tiers → always `URGENT`

### Signal buckets

| Severity | Action |
|---|---|
| `informational` | Logged, visible on dashboard, never pages anyone |
| `review` | Accumulates in review queue, reviewed in batches |
| `urgent` | Immediate — requires human attention today |

### Event-triggered review (not calendar-triggered)

Full vendor reassessments are triggered by **events**, not calendar dates:
- `BREACH_DETECTED`
- `OWNERSHIP_CHANGE`
- `ADMIN_ACCESS_ADDED`
- `SCOPE_SIGNIFICANTLY_EXPANDED`
- `AI_USE_CASE_CHANGED`
- `DPA_LAPSED`
- `DELETION_SLA_MISSED`
- `SUBPROCESSOR_CHANGE`

When `should_trigger_full_review(signal_type, severity)` returns True, emit both a Signal AND an Event record. The Event requires human close-out with an outcome note — this is the audit trail.

### Vendor lifecycle stages

```
initial_review → due_diligence → procurement → privacy_review → provisioning → operational
                                                                                    ↓
                                                                              offboarding → terminated
```

OSINT scanning runs for: `initial_review`, `due_diligence`, `provisioning`, `operational`
Access drift runs for: `operational` only

---

## Key patterns

### Adding a new signal type

1. Add to `SignalType` enum in `core/models.py`
2. Add severity logic in `core/severity_engine.py` — in `compute_severity()`
3. Add to `SIGNAL_TYPE_MAP` in `collectors/runner.py` if it's emitted by OSINT
4. Add to `should_trigger_full_review()` in `severity_engine.py` if it should create an Event

### Adding a new OSINT check

1. Add a `check_*()` function in `collectors/osint.py` that returns a `CheckResult`
2. Add it to the `checks` list in `scan_vendor()`
3. Set `signal_type_on_fail` on the `CheckResult` to map failure → signal
4. Add the mapping to `SIGNAL_TYPE_MAP` in `runner.py`

### Adding a new API endpoint

1. Add the route to the appropriate router in `backend/routers/`
2. Add the corresponding function to `frontend/src/api.js`
3. Use the existing `req()` helper in api.js — don't use raw fetch elsewhere

### Adding a new frontend page

1. Create `frontend/src/pages/NewPage.jsx`
2. Add the route in `frontend/src/main.jsx`
3. Add the nav link in the `Nav` component in `main.jsx`
4. Use shared components from `frontend/src/components/ui.jsx` — don't create one-off styled elements

### Database changes

- Schema lives in `core/db.py` in `init_db()` — use `IF NOT EXISTS` and `ALTER TABLE ADD COLUMN` for migrations
- All DB access goes through functions in `core/db.py` — no raw sqlite3 outside that file
- `db.init_db()` is called on FastAPI startup and is safe to call repeatedly

---

## Environment

### Required
```
ANTHROPIC_API_KEY=sk-ant-...    # Required for doc review agent (backend/agent.py)
JWT_SECRET=...                  # Required for auth token signing (core/auth.py)
```

### Local dev
```bash
# Backend (from vrc_prod/)
pip install -r requirements.txt
python -m core.seed              # Load example vendors + signals
uvicorn backend.main:app --reload --port 8000

# Frontend (from vrc_prod/frontend/)
npm install
npm run dev                      # Proxies /api to localhost:8000
```

### Production
```bash
# On VPS
bash deploy/setup.sh
echo "ANTHROPIC_API_KEY=sk-ant-..." > .env
docker compose up -d
docker exec vrc-backend python -m core.seed
```

---

## Seed data (example vendors)

`core/seed.py` loads 5 realistic vendors for dev:

| Vendor | Stage | Monitoring | Data | Notes |
|---|---|---|---|---|
| Salesforce | operational | high | high | AI vendor, DPA expiring |
| OpenAI | operational | high | high | LLM API, AI vendor |
| Rippling | due_diligence | high | high | Pending SOC2 review |
| Datadog | operational | high | low | Infra integration, no PII |
| Gremlin | initial_review | medium | none | Under evaluation |

---

## What NOT to build here

- **Live IAM connector** — we consume access snapshots, we don't manage access. VendorIntegration records are point-in-time snapshots manually entered or CSV-imported. We diff snapshots; we don't pull live from Okta/AWS/etc.
- **Vendor portal scraping** — doc review agent accepts uploaded files, not live URL crawling. Authentication/scraping is out of scope.
- **Email/SMS alerting** — signals surface in the dashboard UI. Notification integrations (Slack, email) are a future addition; don't build them into the core signal flow.
- **Multi-tenancy** — single-org tool. No user auth, no org separation. If you add auth later, use a simple API key header rather than full OAuth.

---

## Files that are safe to delete

The `vendor_risk_center/` directory (if it exists alongside `vrc_prod/`) is an earlier prototype. Everything useful was copied into `vrc_prod/`. Delete it.

---

## Current gaps / known TODOs

- [ ] Slack/email alerting for urgent signals
- [ ] CSV import for VendorIntegration snapshots (access data in bulk)
- [ ] UAR tracking — when was last access review completed, who approved
- [ ] Contract expiry monitoring (vendor.contract_expiry field exists, no signal emitted yet)
- [ ] HTTPS setup in deploy/setup.sh (certbot step is noted but not automated)
- [ ] Frontend auth (currently no login — add API key header auth before exposing to internet)
- [ ] VirusTotal / SecurityTrails integration in osint.py (stubs ready, need API keys)
- [ ] Subprocessor change detection (field exists on Vendor, no automated detection yet)
