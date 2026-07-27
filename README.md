# Vendor Risk Center

A practitioner-built Third-Party Risk Management (TPRM) platform. Not a general-purpose GRC tool — a focused implementation of the vendor risk lifecycle and monitoring logic that actually matters for a security-owned vendor risk program.

## What it is

Traditional TPRM is calendar-driven (reassess annually) and artifact-driven (collect a SOC2, check a box, file it). That model misses the thing that actually matters: **did anything change since the last review.**

This tool is signal-driven and event-triggered instead. Vendors are monitored continuously — DNS/SSL/email posture, access scope, breach disclosures — and a full human review is triggered by a *change*, not by a calendar date. Annual SOC2 collection still happens, but it's one input among several, not the entire program.

## Two-tier risk model

Every vendor carries two independent risk axes, not one blended score:

```
monitoring_tier:       high | medium | low
data_sensitivity_tier: high | medium | low | none
```

- **`monitoring_tier`** — how closely/how often do we watch this vendor. Drives OSINT scan cadence (daily / weekly / monthly), UAR frequency, and alert sensitivity.
- **`data_sensitivity_tier`** — what's the blast radius if this vendor is compromised. Drives DPA requirements, deletion SLA obligations, and attestation cadence.

They're kept separate deliberately. A deeply-integrated infra vendor with no PII (`high` monitoring / `none` data) is a materially different risk profile than a low-access SaaS tool sitting on customer PII (`low` monitoring / `high` data). Collapsing both into a single "medium risk" rating destroys that distinction — and it's exactly the distinction that should drive different controls.

Signal severity is never hardcoded to a signal type. It's computed as the intersection of signal type × monitoring tier × data sensitivity tier (`core/severity_engine.py`). A missing DMARC record on a `low`/`none` vendor is informational noise. The same gap on a `high`/`high` vendor is review-worthy. A disclosed breach, admin access being added, or a missed deletion SLA is always urgent regardless of tier — some things don't need a matrix.

## Lifecycle stages

```
initial_review → due_diligence → procurement → privacy_review → provisioning → operational
                                                                                    ↓
                                                                              offboarding → terminated
```

OSINT scanning runs during `initial_review`, `due_diligence`, `provisioning`, and `operational`. Access drift monitoring runs only during `operational` — there's no baseline to drift against before access has actually been provisioned.

## OSINT scanner

Runs automatically on a per-vendor cadence set by `monitoring_tier` (daily / weekly / monthly), or on demand from the vendor detail page. Checks a vendor's domain for:

- **DNS resolution** — basic reachability
- **SSL/TLS certificate** — validity, expiry window, issuer
- **DMARC policy** — presence and enforcement level (`p=reject`/`quarantine` vs `p=none`)
- **SPF record** — presence and whether it actually restricts senders (flags `+all`)
- **Security headers** — HSTS, X-Content-Type-Options, X-Frame-Options
- **Subdomain enumeration** — via certificate transparency logs (crt.sh), informational only
- **Breach history** — HaveIBeenPwned domain search
- **VirusTotal domain reputation** — malicious/suspicious verdicts and reputation score (requires `VIRUSTOTAL_API_KEY`; degrades gracefully to a no-op pass if unset)

Every failed check maps to a `SignalType` and runs through the severity engine — the scanner never decides severity itself, it only reports findings.

## Access snapshot & drift detection

Users record a vendor's access footprint as **point-in-time snapshots**: system name, access type (API key, OAuth, SSO/SCIM, service account, direct DB, agent access), scope (read/write/admin), and an admin flag. This is intentionally **not a live IAM connector** — it doesn't pull from Okta, AWS IAM, or anything else in real time. It consumes whatever snapshot data you give it (entered manually today, CSV import planned) and diffs snapshots against each other. If you want live access data, that's a different tool; this one assumes you already know how to get an access export and just needs somewhere to compare it over time.

Once a set of snapshots is reviewed and approved, it's **locked as the baseline**. From that point, every subsequent snapshot is diffed against the locked baseline, not against the previous snapshot — so drift is always measured from the last human-approved state, not from whatever was recorded most recently. The diff catches:

- **New systems** appearing that weren't in the baseline
- **Scope escalation** (read → write → admin) on an existing system
- **Admin flag added** where it wasn't set before
- **Access mechanism changed** (e.g. API key → OAuth) — flagged for verification, not automatically bad

Any scope change to `admin` is always urgent, independent of vendor tier. Everything else scales with `monitoring_tier` the same way OSINT signals do. Drift checks run every 12 hours for `operational` vendors, or on demand.

## Document review agent

Upload a SOC 2 report, pentest summary, ISO 27001 statement, trust portal export, or DPA (PDF or text) from the vendor detail page. Claude (`claude-sonnet-4-6`) reads it and assesses it against a fixed 19-control TPRM checklist spanning:

- **Access control** (MFA, access reviews, least privilege, privileged access monitoring)
- **Data protection** (encryption at rest/in transit, retention/deletion policy, tenant isolation)
- **Incident response** (documented plan, notification SLA)
- **Vulnerability management** (program in place, annual pentest)
- **Business continuity** (BC/DR plan, RTO)
- **Supply chain** (subprocessor disclosure, supply chain controls)
- **AI-specific controls** (training data practices, model versioning, inference data retention) — only relevant for vendors flagged `is_ai_vendor`

The model is instructed to be evidence-based: a control is only marked `covered` if the document explicitly addresses it, never inferred. Output is a coverage score, per-control status (`covered` / `partial` / `not_covered` / `not_applicable`) with cited evidence or a specific gap, key findings, and a recommended follow-up question for the vendor. If `ANTHROPIC_API_KEY` isn't set, the endpoint returns a stub response explaining that instead of failing silently.

## How to use it

1. **Register an account** — email/password, session held in an httpOnly cookie. No org/multi-tenancy: every vendor, signal, and event you create is scoped to your user only.
2. **Add a vendor** — name, domain, owner, initial lifecycle stage, and the two risk tiers. Domain is what the OSINT scanner targets.
3. **Run a scan** — triggers immediately from the vendor detail page, or let the scheduler pick it up on the vendor's monitoring-tier cadence.
4. **Review signals** — the dashboard signal queue and per-vendor Signals tab show open findings by severity. Reviewing a signal requires a resolution note — that's the audit trail.
5. **Record access snapshots** — log a vendor's integrations under the Access tab as they're provisioned; lock a baseline once reviewed.
6. **Upload docs** — SOC2/pentest/etc. from the vendor detail page for automated control-checklist review.
7. **Close events** — anything that triggers a full review (breach, ownership change, admin access added, scope expansion, AI use case change, subprocessor change, missed deletion SLA) creates an Event that requires a human-entered outcome to close, independent of the signal queue.

## Tech stack

- **Backend**: FastAPI + Python 3.12, raw `sqlite3` (no ORM — schema is small enough to stay explicit)
- **Auth**: JWT in an httpOnly/Secure/SameSite=Lax cookie, `bcrypt` password hashing
- **Frontend**: React 18 + Vite + Tailwind CSS, React Router
- **Scheduler**: APScheduler running inside the FastAPI lifespan (OSINT scans hourly-checked, attestation checks every 6h, access drift every 12h)
- **Document review**: Anthropic API (`claude-sonnet-4-6`)
- **OSINT sources**: direct SSL socket inspection, raw DNS TXT queries, crt.sh, HaveIBeenPwned, VirusTotal
- **Deploy**: Docker Compose (backend / frontend / nginx) on a plain Ubuntu VPS, nginx reverse-proxying `/api/` to the backend

### Environment

```
ANTHROPIC_API_KEY   # required — document review agent
JWT_SECRET          # required — auth token signing
VIRUSTOTAL_API_KEY  # optional — domain reputation check degrades gracefully without it
```

### Local dev

```bash
# Backend (from repo root)
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000

# Frontend (from frontend/)
npm install
npm run dev
```
