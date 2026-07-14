"""
Vendor Risk Center — FastAPI Backend
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core import db
from backend.routers import vendors, signals, scans, events, attestations, auth
from backend.scheduler import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(title="Vendor Risk Center", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router,         prefix="/api/auth",         tags=["auth"])
app.include_router(vendors.router,      prefix="/api/vendors",      tags=["vendors"])
app.include_router(signals.router,      prefix="/api/signals",      tags=["signals"])
app.include_router(scans.router,        prefix="/api/scans",        tags=["scans"])
app.include_router(events.router,       prefix="/api/events",       tags=["events"])
app.include_router(attestations.router, prefix="/api/attestations", tags=["attestations"])


@app.get("/api/stats")
def get_stats():
    all_vendors  = db.list_vendors()
    open_signals = db.get_signals(reviewed=False)
    pending_events = db.get_events(pending_review_only=True)

    by_stage = {}
    for v in all_vendors:
        by_stage[v.stage.value] = by_stage.get(v.stage.value, 0) + 1

    by_severity = {"urgent": 0, "review": 0, "informational": 0}
    for s in open_signals:
        by_severity[s.severity.value] = by_severity.get(s.severity.value, 0) + 1

    return {
        "vendor_count":       len(all_vendors),
        "vendors_by_stage":   by_stage,
        "open_signals":       len(open_signals),
        "signals_by_severity": by_severity,
        "pending_events":     len(pending_events),
        "ai_vendors":         sum(1 for v in all_vendors if v.is_ai_vendor),
    }


@app.get("/health")
def health():
    return {"status": "ok"}
