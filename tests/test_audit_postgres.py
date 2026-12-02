"""Phase 2: INSERT-only PostgreSQL audit backend.

Tests that need a live database run when TEST_DATABASE_URL is set (CI
provides a Postgres service container) and are skipped otherwise. The
fallback test needs no database and always runs.
"""
import os
import uuid

import pytest

import src.audit as audit_module

DSN = os.environ.get("TEST_DATABASE_URL")
needs_db = pytest.mark.skipif(not DSN, reason="TEST_DATABASE_URL not set")


@pytest.fixture
def pg_backend(monkeypatch):
    monkeypatch.setenv("AUDIT_BACKEND", "postgres")
    monkeypatch.setenv("DATABASE_URL", DSN)
    audit_module.reset_store()
    yield audit_module.get_store()
    audit_module.reset_store()


@needs_db
def test_postgres_backend_selected(pg_backend):
    info = audit_module.backend_info()
    assert info["backend"] == "postgres" and info["fallback_reason"] is None


@needs_db
def test_postgres_log_and_latest(pg_backend):
    aid = f"pg-{uuid.uuid4()}"
    audit_module.log_event(aid, "risk_score", "TXN-PG-1", {"prob": 0.1})
    audit_module.log_event(aid, "risk_score", "TXN-PG-1", {"prob": 0.9})
    event = audit_module.get_event(aid)
    assert event["subject_id"] == "TXN-PG-1"
    assert event["payload"]["prob"] == 0.9  # latest append wins on read
    assert audit_module.get_event(f"missing-{uuid.uuid4()}") is None


@needs_db
@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_log SET payload = '{}'::jsonb WHERE audit_id = %s",
        "DELETE FROM audit_log WHERE audit_id = %s",
    ],
)
def test_postgres_rejects_update_and_delete(pg_backend, statement):
    import psycopg

    aid = f"pg-{uuid.uuid4()}"
    audit_module.log_event(aid, "evidence_packet", "DSP-PG-1", {"recommendation": "FIGHT"})
    with psycopg.connect(DSN, autocommit=True) as conn:
        with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
            conn.execute(statement, (aid,))
    assert audit_module.get_event(aid)["payload"]["recommendation"] == "FIGHT"


@needs_db
def test_postgres_rejects_truncate(pg_backend):
    import psycopg

    with psycopg.connect(DSN, autocommit=True) as conn:
        with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
            conn.execute("TRUNCATE audit_log")


def test_unreachable_postgres_falls_back_to_jsonl(monkeypatch, tmp_path):
    monkeypatch.setattr(audit_module, "LOG_PATH", tmp_path / "audit_log.jsonl")
    monkeypatch.setenv("AUDIT_BACKEND", "postgres")
    monkeypatch.setenv("DATABASE_URL", "postgresql://nobody@127.0.0.1:1/none?connect_timeout=1")
    audit_module.reset_store()
    try:
        info = audit_module.backend_info()
        assert info["backend"] == "jsonl"
        assert info["requested"] == "postgres"
        assert info["fallback_reason"]
        # and it still records decisions
        audit_module.log_event("fb-1", "risk_score", "TXN-FB", {"prob": 0.5})
        assert audit_module.get_event("fb-1")["subject_id"] == "TXN-FB"
    finally:
        audit_module.reset_store()


def test_system_info_reports_backend_and_mode(monkeypatch):
    from fastapi.testclient import TestClient

    from src.api import app

    monkeypatch.delenv("AUDIT_BACKEND", raising=False)
    monkeypatch.delenv("THRESHOLD_MODE", raising=False)
    audit_module.reset_store()
    body = TestClient(app).get("/system/info").json()
    assert body["audit"]["backend"] == "jsonl"
    assert body["default_threshold_mode"] == "precision_floor"
    assert set(body["available_threshold_modes"]) == {"precision_floor", "cost"}
    audit_module.reset_store()
