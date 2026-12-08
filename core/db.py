"""
Vendor Risk Center — Database Layer
=====================================
SQLite via raw sqlite3 for simplicity and portability.
No ORM dependency — the schema is small enough to be explicit.

For production use, swap the DB_PATH and connection logic for Postgres.
"""

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional

from core.models import (
    Vendor, VendorIntegration, Signal, Attestation, Event,
    MonitoringTier, DataSensitivityTier, LifecycleStage,
    SignalSeverity, SignalType, AccessType, AccessScope,
    AttestationType, EventType
)
from core.auth import User

DB_PATH = Path(os.environ.get("VRC_DB_PATH") or (Path(__file__).parent.parent / "data" / "vrc.db"))


@contextmanager
def get_conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _add_column_if_missing(conn, table: str, column: str, coltype: str):
    existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {coltype}")


def init_db():
    """Create all tables. Safe to call multiple times (IF NOT EXISTS)."""
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id              TEXT PRIMARY KEY,
                email           TEXT UNIQUE NOT NULL,
                hashed_password TEXT NOT NULL,
                name            TEXT,
                is_admin        INTEGER DEFAULT 0,
                created_at      TEXT
            );

            CREATE TABLE IF NOT EXISTS vendors (
                id                    TEXT PRIMARY KEY,
                user_id               TEXT,
                name                  TEXT NOT NULL,
                domain                TEXT,
                description           TEXT,
                owner                 TEXT,
                stage                 TEXT,
                monitoring_tier       TEXT,
                data_sensitivity_tier TEXT,
                is_ai_vendor          INTEGER DEFAULT 0,
                ai_use_cases          TEXT DEFAULT '[]',
                ai_trains_on_our_data INTEGER,
                ai_model_type         TEXT,
                created_at            TEXT,
                onboarded_at          TEXT,
                last_reviewed_at      TEXT,
                next_attestation_due  TEXT,
                contract_expiry       TEXT,
                dpa_on_file           INTEGER DEFAULT 0,
                dpa_expiry            TEXT,
                nda_signed            INTEGER DEFAULT 0,
                notes                 TEXT
            );

            CREATE TABLE IF NOT EXISTS vendor_integrations (
                id              TEXT PRIMARY KEY,
                user_id         TEXT,
                vendor_id       TEXT NOT NULL,
                system_name     TEXT,
                access_type     TEXT,
                scope           TEXT,
                description     TEXT,
                is_admin        INTEGER DEFAULT 0,
                snapshot_date   TEXT,
                source          TEXT,
                baseline_locked INTEGER DEFAULT 0,
                notes           TEXT,
                FOREIGN KEY (vendor_id) REFERENCES vendors(id)
            );

            CREATE TABLE IF NOT EXISTS signals (
                id                   TEXT PRIMARY KEY,
                user_id              TEXT,
                vendor_id            TEXT NOT NULL,
                signal_type          TEXT,
                severity             TEXT,
                title                TEXT,
                detail               TEXT,
                source               TEXT,
                detected_at          TEXT,
                reviewed             INTEGER DEFAULT 0,
                reviewed_at          TEXT,
                reviewed_by          TEXT,
                resolution           TEXT,
                triggers_full_review INTEGER DEFAULT 0,
                FOREIGN KEY (vendor_id) REFERENCES vendors(id)
            );

            CREATE TABLE IF NOT EXISTS attestations (
                id               TEXT PRIMARY KEY,
                user_id          TEXT,
                vendor_id        TEXT NOT NULL,
                attestation_type TEXT,
                confirmed        INTEGER DEFAULT 0,
                confirmed_at     TEXT,
                confirmed_by     TEXT,
                due_date         TEXT,
                expiry_date      TEXT,
                evidence_ref     TEXT,
                notes            TEXT,
                FOREIGN KEY (vendor_id) REFERENCES vendors(id)
            );

            CREATE TABLE IF NOT EXISTS events (
                id                    TEXT PRIMARY KEY,
                user_id               TEXT,
                vendor_id             TEXT NOT NULL,
                event_type            TEXT,
                title                 TEXT,
                detail                TEXT,
                occurred_at           TEXT,
                logged_by             TEXT,
                review_required       INTEGER DEFAULT 1,
                review_completed      INTEGER DEFAULT 0,
                review_completed_at   TEXT,
                review_completed_by   TEXT,
                outcome               TEXT,
                FOREIGN KEY (vendor_id) REFERENCES vendors(id)
            );

            CREATE INDEX IF NOT EXISTS idx_signals_vendor    ON signals(vendor_id);
            CREATE INDEX IF NOT EXISTS idx_signals_severity  ON signals(severity, reviewed);
            CREATE INDEX IF NOT EXISTS idx_events_vendor     ON events(vendor_id);
            CREATE INDEX IF NOT EXISTS idx_events_review     ON events(review_required, review_completed);
            CREATE INDEX IF NOT EXISTS idx_integrations_vendor ON vendor_integrations(vendor_id);
            CREATE INDEX IF NOT EXISTS idx_attestations_vendor ON attestations(vendor_id);
        """)

        # Migration path for databases created before user scoping existed.
        for table in ("vendors", "vendor_integrations", "signals", "attestations", "events"):
            _add_column_if_missing(conn, table, "user_id", "TEXT")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_vendors_user ON vendors(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_signals_user ON signals(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_events_user  ON events(user_id)")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _dt(v) -> Optional[str]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.isoformat()
    return str(v)


def _parse_dt(v) -> Optional[datetime]:
    if not v:
        return None
    try:
        return datetime.fromisoformat(v)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# User CRUD
# ---------------------------------------------------------------------------

def create_user(u: User):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO users (id, email, hashed_password, name, is_admin, created_at)
            VALUES (:id, :email, :hashed_password, :name, :is_admin, :created_at)
        """, {
            "id": u.id, "email": u.email.lower(),
            "hashed_password": u.hashed_password,
            "name": u.name, "is_admin": int(u.is_admin),
            "created_at": _dt(u.created_at),
        })


def get_user(user_id: str) -> Optional[User]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _row_to_user(row) if row else None


def get_user_by_email(email: str) -> Optional[User]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?", (email.lower(),)
        ).fetchone()
    return _row_to_user(row) if row else None


def _row_to_user(row) -> User:
    return User(
        id=row["id"], email=row["email"],
        hashed_password=row["hashed_password"],
        name=row["name"] or "", is_admin=bool(row["is_admin"]),
        created_at=_parse_dt(row["created_at"]) or datetime.utcnow(),
    )


# ---------------------------------------------------------------------------
# Vendor CRUD
# ---------------------------------------------------------------------------

def upsert_vendor(v: Vendor):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO vendors VALUES (
                :id, :user_id, :name, :domain, :description, :owner, :stage,
                :monitoring_tier, :data_sensitivity_tier,
                :is_ai_vendor, :ai_use_cases, :ai_trains_on_our_data, :ai_model_type,
                :created_at, :onboarded_at, :last_reviewed_at, :next_attestation_due,
                :contract_expiry, :dpa_on_file, :dpa_expiry, :nda_signed, :notes
            )
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name, domain=excluded.domain,
                description=excluded.description, owner=excluded.owner,
                stage=excluded.stage,
                monitoring_tier=excluded.monitoring_tier,
                data_sensitivity_tier=excluded.data_sensitivity_tier,
                is_ai_vendor=excluded.is_ai_vendor,
                ai_use_cases=excluded.ai_use_cases,
                ai_trains_on_our_data=excluded.ai_trains_on_our_data,
                ai_model_type=excluded.ai_model_type,
                onboarded_at=excluded.onboarded_at,
                last_reviewed_at=excluded.last_reviewed_at,
                next_attestation_due=excluded.next_attestation_due,
                contract_expiry=excluded.contract_expiry,
                dpa_on_file=excluded.dpa_on_file,
                dpa_expiry=excluded.dpa_expiry,
                nda_signed=excluded.nda_signed,
                notes=excluded.notes
        """, {
            "id": v.id, "user_id": v.user_id, "name": v.name, "domain": v.domain,
            "description": v.description, "owner": v.owner,
            "stage": v.stage.value,
            "monitoring_tier": v.monitoring_tier.value,
            "data_sensitivity_tier": v.data_sensitivity_tier.value,
            "is_ai_vendor": int(v.is_ai_vendor),
            "ai_use_cases": json.dumps(v.ai_use_cases),
            "ai_trains_on_our_data": (
                None if v.ai_trains_on_our_data is None
                else int(v.ai_trains_on_our_data)
            ),
            "ai_model_type": v.ai_model_type,
            "created_at": _dt(v.created_at),
            "onboarded_at": _dt(v.onboarded_at),
            "last_reviewed_at": _dt(v.last_reviewed_at),
            "next_attestation_due": _dt(v.next_attestation_due),
            "contract_expiry": _dt(v.contract_expiry),
            "dpa_on_file": int(v.dpa_on_file),
            "dpa_expiry": _dt(v.dpa_expiry),
            "nda_signed": int(v.nda_signed),
            "notes": v.notes,
        })


def get_vendor(vendor_id: str, user_id: Optional[str] = None) -> Optional[Vendor]:
    with get_conn() as conn:
        if user_id:
            row = conn.execute(
                "SELECT * FROM vendors WHERE id = ? AND user_id = ?", (vendor_id, user_id)
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM vendors WHERE id = ?", (vendor_id,)
            ).fetchone()
    return _row_to_vendor(row) if row else None


def get_vendor_by_name(name: str, user_id: Optional[str] = None) -> Optional[Vendor]:
    with get_conn() as conn:
        if user_id:
            row = conn.execute(
                "SELECT * FROM vendors WHERE LOWER(name) = LOWER(?) AND user_id = ?",
                (name, user_id)
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM vendors WHERE LOWER(name) = LOWER(?)", (name,)
            ).fetchone()
    return _row_to_vendor(row) if row else None


def list_vendors(stage: Optional[str] = None, user_id: Optional[str] = None) -> list[Vendor]:
    clauses, params = [], []
    if stage:
        clauses.append("stage = ?"); params.append(stage)
    if user_id:
        clauses.append("user_id = ?"); params.append(user_id)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM vendors {where} ORDER BY name", params
        ).fetchall()
    return [_row_to_vendor(r) for r in rows]


def _row_to_vendor(row) -> Vendor:
    return Vendor(
        id=row["id"], user_id=row["user_id"] or "", name=row["name"], domain=row["domain"] or "",
        description=row["description"] or "", owner=row["owner"] or "",
        stage=LifecycleStage(row["stage"]),
        monitoring_tier=MonitoringTier(row["monitoring_tier"]),
        data_sensitivity_tier=DataSensitivityTier(row["data_sensitivity_tier"]),
        is_ai_vendor=bool(row["is_ai_vendor"]),
        ai_use_cases=json.loads(row["ai_use_cases"] or "[]"),
        ai_trains_on_our_data=(
            None if row["ai_trains_on_our_data"] is None
            else bool(row["ai_trains_on_our_data"])
        ),
        ai_model_type=row["ai_model_type"] or "",
        created_at=_parse_dt(row["created_at"]) or datetime.utcnow(),
        onboarded_at=_parse_dt(row["onboarded_at"]),
        last_reviewed_at=_parse_dt(row["last_reviewed_at"]),
        next_attestation_due=_parse_dt(row["next_attestation_due"]),
        contract_expiry=_parse_dt(row["contract_expiry"]),
        dpa_on_file=bool(row["dpa_on_file"]),
        dpa_expiry=_parse_dt(row["dpa_expiry"]),
        nda_signed=bool(row["nda_signed"]),
        notes=row["notes"] or "",
    )


# ---------------------------------------------------------------------------
# VendorIntegration CRUD
# ---------------------------------------------------------------------------

def upsert_integration(i: VendorIntegration):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO vendor_integrations VALUES (
                :id, :user_id, :vendor_id, :system_name, :access_type, :scope,
                :description, :is_admin, :snapshot_date, :source,
                :baseline_locked, :notes
            )
            ON CONFLICT(id) DO UPDATE SET
                system_name=excluded.system_name,
                access_type=excluded.access_type,
                scope=excluded.scope,
                description=excluded.description,
                is_admin=excluded.is_admin,
                snapshot_date=excluded.snapshot_date,
                source=excluded.source,
                baseline_locked=excluded.baseline_locked,
                notes=excluded.notes
        """, {
            "id": i.id, "user_id": i.user_id, "vendor_id": i.vendor_id,
            "system_name": i.system_name,
            "access_type": i.access_type.value,
            "scope": i.scope.value,
            "description": i.description,
            "is_admin": int(i.is_admin),
            "snapshot_date": _dt(i.snapshot_date),
            "source": i.source,
            "baseline_locked": int(i.baseline_locked),
            "notes": i.notes,
        })


def get_integrations(vendor_id: str, user_id: Optional[str] = None) -> list[VendorIntegration]:
    with get_conn() as conn:
        if user_id:
            rows = conn.execute(
                "SELECT * FROM vendor_integrations WHERE vendor_id = ? AND user_id = ? ORDER BY system_name",
                (vendor_id, user_id)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM vendor_integrations WHERE vendor_id = ? ORDER BY system_name",
                (vendor_id,)
            ).fetchall()
    return [_row_to_integration(r) for r in rows]


def _row_to_integration(row) -> VendorIntegration:
    return VendorIntegration(
        id=row["id"], user_id=row["user_id"] or "", vendor_id=row["vendor_id"],
        system_name=row["system_name"] or "",
        access_type=AccessType(row["access_type"]),
        scope=AccessScope(row["scope"]),
        description=row["description"] or "",
        is_admin=bool(row["is_admin"]),
        snapshot_date=_parse_dt(row["snapshot_date"]) or datetime.utcnow(),
        source=row["source"] or "manual",
        baseline_locked=bool(row["baseline_locked"]),
        notes=row["notes"] or "",
    )


# ---------------------------------------------------------------------------
# Signal CRUD
# ---------------------------------------------------------------------------

def insert_signal(s: Signal):
    with get_conn() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO signals VALUES (
                :id, :user_id, :vendor_id, :signal_type, :severity, :title, :detail,
                :source, :detected_at, :reviewed, :reviewed_at, :reviewed_by,
                :resolution, :triggers_full_review
            )
        """, {
            "id": s.id, "user_id": s.user_id, "vendor_id": s.vendor_id,
            "signal_type": s.signal_type.value,
            "severity": s.severity.value,
            "title": s.title, "detail": s.detail, "source": s.source,
            "detected_at": _dt(s.detected_at),
            "reviewed": int(s.reviewed),
            "reviewed_at": _dt(s.reviewed_at),
            "reviewed_by": s.reviewed_by,
            "resolution": s.resolution,
            "triggers_full_review": int(s.triggers_full_review),
        })


def get_signals(
    vendor_id: Optional[str] = None,
    vendor_ids: Optional[list[str]] = None,
    severity: Optional[str] = None,
    reviewed: Optional[bool] = None,
    limit: int = 200,
    user_id: Optional[str] = None,
) -> list[Signal]:
    if vendor_ids is not None and not vendor_ids:
        return []
    clauses, params = [], []
    if vendor_ids is not None:
        placeholders = ",".join("?" * len(vendor_ids))
        clauses.append(f"vendor_id IN ({placeholders})"); params.extend(vendor_ids)
    elif vendor_id:
        clauses.append("vendor_id = ?"); params.append(vendor_id)
    if severity:
        clauses.append("severity = ?"); params.append(severity)
    if reviewed is not None:
        clauses.append("reviewed = ?"); params.append(int(reviewed))
    if user_id:
        clauses.append("user_id = ?"); params.append(user_id)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM signals {where} ORDER BY detected_at DESC LIMIT ?",
            params + [limit]
        ).fetchall()
    return [_row_to_signal(r) for r in rows]


def mark_signal_reviewed(signal_id: str, reviewed_by: str, resolution: str):
    with get_conn() as conn:
        conn.execute("""
            UPDATE signals SET reviewed=1, reviewed_at=?, reviewed_by=?, resolution=?
            WHERE id=?
        """, (_dt(datetime.utcnow()), reviewed_by, resolution, signal_id))


def _row_to_signal(row) -> Signal:
    return Signal(
        id=row["id"], user_id=row["user_id"] or "", vendor_id=row["vendor_id"],
        signal_type=SignalType(row["signal_type"]),
        severity=SignalSeverity(row["severity"]),
        title=row["title"] or "", detail=row["detail"] or "",
        source=row["source"] or "",
        detected_at=_parse_dt(row["detected_at"]) or datetime.utcnow(),
        reviewed=bool(row["reviewed"]),
        reviewed_at=_parse_dt(row["reviewed_at"]),
        reviewed_by=row["reviewed_by"] or "",
        resolution=row["resolution"] or "",
        triggers_full_review=bool(row["triggers_full_review"]),
    )


# ---------------------------------------------------------------------------
# Attestation CRUD
# ---------------------------------------------------------------------------

def upsert_attestation(a: Attestation):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO attestations VALUES (
                :id, :user_id, :vendor_id, :attestation_type, :confirmed, :confirmed_at,
                :confirmed_by, :due_date, :expiry_date, :evidence_ref, :notes
            )
            ON CONFLICT(id) DO UPDATE SET
                confirmed=excluded.confirmed,
                confirmed_at=excluded.confirmed_at,
                confirmed_by=excluded.confirmed_by,
                due_date=excluded.due_date,
                expiry_date=excluded.expiry_date,
                evidence_ref=excluded.evidence_ref,
                notes=excluded.notes
        """, {
            "id": a.id, "user_id": a.user_id, "vendor_id": a.vendor_id,
            "attestation_type": a.attestation_type.value,
            "confirmed": int(a.confirmed),
            "confirmed_at": _dt(a.confirmed_at),
            "confirmed_by": a.confirmed_by,
            "due_date": _dt(a.due_date),
            "expiry_date": _dt(a.expiry_date),
            "evidence_ref": a.evidence_ref,
            "notes": a.notes,
        })


def get_attestations(vendor_id: str, user_id: Optional[str] = None) -> list[Attestation]:
    with get_conn() as conn:
        if user_id:
            rows = conn.execute(
                "SELECT * FROM attestations WHERE vendor_id = ? AND user_id = ? ORDER BY attestation_type",
                (vendor_id, user_id)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM attestations WHERE vendor_id = ? ORDER BY attestation_type",
                (vendor_id,)
            ).fetchall()
    return [_row_to_attestation(r) for r in rows]


def _row_to_attestation(row) -> Attestation:
    return Attestation(
        id=row["id"], user_id=row["user_id"] or "", vendor_id=row["vendor_id"],
        attestation_type=AttestationType(row["attestation_type"]),
        confirmed=bool(row["confirmed"]),
        confirmed_at=_parse_dt(row["confirmed_at"]),
        confirmed_by=row["confirmed_by"] or "",
        due_date=_parse_dt(row["due_date"]),
        expiry_date=_parse_dt(row["expiry_date"]),
        evidence_ref=row["evidence_ref"] or "",
        notes=row["notes"] or "",
    )


# ---------------------------------------------------------------------------
# Event CRUD
# ---------------------------------------------------------------------------

def insert_event(e: Event):
    with get_conn() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO events VALUES (
                :id, :user_id, :vendor_id, :event_type, :title, :detail,
                :occurred_at, :logged_by, :review_required,
                :review_completed, :review_completed_at,
                :review_completed_by, :outcome
            )
        """, {
            "id": e.id, "user_id": e.user_id, "vendor_id": e.vendor_id,
            "event_type": e.event_type.value,
            "title": e.title, "detail": e.detail,
            "occurred_at": _dt(e.occurred_at),
            "logged_by": e.logged_by,
            "review_required": int(e.review_required),
            "review_completed": int(e.review_completed),
            "review_completed_at": _dt(e.review_completed_at),
            "review_completed_by": e.review_completed_by,
            "outcome": e.outcome,
        })


def get_events(
    vendor_id: Optional[str] = None,
    pending_review_only: bool = False,
    user_id: Optional[str] = None,
) -> list[Event]:
    clauses, params = [], []
    if vendor_id:
        clauses.append("vendor_id = ?"); params.append(vendor_id)
    if pending_review_only:
        clauses.append("review_required = 1 AND review_completed = 0")
    if user_id:
        clauses.append("user_id = ?"); params.append(user_id)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM events {where} ORDER BY occurred_at DESC",
            params
        ).fetchall()
    return [_row_to_event(r) for r in rows]


def _row_to_event(row) -> Event:
    return Event(
        id=row["id"], user_id=row["user_id"] or "", vendor_id=row["vendor_id"],
        event_type=EventType(row["event_type"]),
        title=row["title"] or "", detail=row["detail"] or "",
        occurred_at=_parse_dt(row["occurred_at"]) or datetime.utcnow(),
        logged_by=row["logged_by"] or "",
        review_required=bool(row["review_required"]),
        review_completed=bool(row["review_completed"]),
        review_completed_at=_parse_dt(row["review_completed_at"]),
        review_completed_by=row["review_completed_by"] or "",
        outcome=row["outcome"] or "",
    )
