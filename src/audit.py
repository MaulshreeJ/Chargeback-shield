"""Append-only audit trail with two interchangeable backends.

* ``jsonl`` (default) -- one JSON object per line in reports/audit_log.jsonl.
  Deliberately not SQLite: this project's folder can live on a mounted or
  synced drive where SQLite's file locking fails with "disk I/O error". A
  plain append-only file has no locking requirements and is trivially
  inspectable (grep it, or load it into pandas).

* ``postgres`` (Phase 2) -- an INSERT-only PostgreSQL table. "Append-only" is
  enforced by the database itself, not just by convention in this code: a
  trigger rejects every UPDATE, DELETE and TRUNCATE on the table, so even a
  bug (or a person with a SQL prompt using the app's role) cannot rewrite
  history.

Backend selection: set ``AUDIT_BACKEND=postgres`` and ``DATABASE_URL``. If
Postgres is requested but cannot be reached, the trail falls back to JSONL
and says so in ``backend_info()`` -- an audit outage must never take down
scoring or the evidence engine.

Every risk score and every evidence-packet decision gets one record, so any
single decision can be pulled back out with its exact inputs and rationale.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

LOG_PATH = Path(__file__).resolve().parent.parent / "reports" / "audit_log.jsonl"

POSTGRES_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_log (
    id          BIGSERIAL PRIMARY KEY,
    audit_id    TEXT        NOT NULL,
    event_type  TEXT        NOT NULL,
    subject_id  TEXT        NOT NULL,
    payload     JSONB       NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS audit_log_audit_id_idx ON audit_log (audit_id, id DESC);

CREATE OR REPLACE FUNCTION audit_log_reject_mutation() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'audit_log is append-only: % is not permitted', TG_OP;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS audit_log_no_update_delete ON audit_log;
CREATE TRIGGER audit_log_no_update_delete
    BEFORE UPDATE OR DELETE ON audit_log
    FOR EACH ROW EXECUTE FUNCTION audit_log_reject_mutation();

DROP TRIGGER IF EXISTS audit_log_no_truncate ON audit_log;
CREATE TRIGGER audit_log_no_truncate
    BEFORE TRUNCATE ON audit_log
    FOR EACH STATEMENT EXECUTE FUNCTION audit_log_reject_mutation();
"""


class JsonlAuditStore:
    name = "jsonl"

    def __init__(self, path: Path | None = None):
        self.path = path

    def _path(self) -> Path:
        # Resolved at call time so tests can monkeypatch LOG_PATH.
        return self.path or LOG_PATH

    def append(self, record: dict) -> None:
        path = self._path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, default=str) + "\n")

    def latest(self, audit_id: str) -> dict | None:
        path = self._path()
        if not path.exists():
            return None
        match = None
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                record = json.loads(line)
                if record["audit_id"] == audit_id:
                    match = record
        return match


class PostgresAuditStore:
    name = "postgres"

    def __init__(self, dsn: str):
        import psycopg  # imported lazily: only needed when this backend is used

        self._psycopg = psycopg
        self.dsn = dsn
        with psycopg.connect(dsn, autocommit=True, connect_timeout=5) as conn:
            conn.execute(POSTGRES_SCHEMA)

    def append(self, record: dict) -> None:
        from psycopg.types.json import Jsonb

        with self._psycopg.connect(self.dsn, autocommit=True) as conn:
            conn.execute(
                "INSERT INTO audit_log (audit_id, event_type, subject_id, payload, created_at) "
                "VALUES (%s, %s, %s, %s, %s)",
                (
                    record["audit_id"],
                    record["event_type"],
                    record["subject_id"],
                    Jsonb(json.loads(json.dumps(record["payload"], default=str))),
                    record["created_at"],
                ),
            )

    def latest(self, audit_id: str) -> dict | None:
        with self._psycopg.connect(self.dsn) as conn:
            row = conn.execute(
                "SELECT audit_id, event_type, subject_id, payload, created_at "
                "FROM audit_log WHERE audit_id = %s ORDER BY id DESC LIMIT 1",
                (audit_id,),
            ).fetchone()
        if row is None:
            return None
        return {
            "audit_id": row[0],
            "event_type": row[1],
            "subject_id": row[2],
            "payload": row[3],
            "created_at": row[4].isoformat(),
        }


_store = None
_fallback_reason: str | None = None


def _build_store():
    global _fallback_reason
    _fallback_reason = None
    requested = os.environ.get("AUDIT_BACKEND", "jsonl").strip().lower()
    if requested == "postgres":
        dsn = os.environ.get("DATABASE_URL", "")
        if not dsn:
            _fallback_reason = "AUDIT_BACKEND=postgres but DATABASE_URL is not set"
        else:
            try:
                return PostgresAuditStore(dsn)
            except Exception as exc:  # unreachable DB, driver missing, bad DSN...
                _fallback_reason = f"Postgres unavailable ({exc.__class__.__name__}); using JSONL"
        logger.warning("Audit trail falling back to JSONL: %s", _fallback_reason)
    return JsonlAuditStore()


def get_store():
    global _store
    if _store is None:
        _store = _build_store()
    return _store


def reset_store() -> None:
    """Forces the backend to be re-selected from the environment (tests)."""
    global _store
    _store = None


def backend_info() -> dict:
    store = get_store()
    return {
        "backend": store.name,
        "requested": os.environ.get("AUDIT_BACKEND", "jsonl").strip().lower(),
        "fallback_reason": _fallback_reason,
    }


def log_event(audit_id: str, event_type: str, subject_id: str, payload: dict) -> None:
    record = {
        "audit_id": audit_id,
        "event_type": event_type,
        "subject_id": subject_id,
        "payload": payload,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    get_store().append(record)


def get_event(audit_id: str) -> dict | None:
    """Returns the most recent record for this audit_id, or None."""
    return get_store().latest(audit_id)
