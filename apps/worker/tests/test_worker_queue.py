"""Worker queue tests: SELECT … FOR UPDATE SKIP LOCKED claims each run exactly once, and uploads are
blocked on the local provider. Requires a migrated Postgres at TROVE_TEST_DATABASE_URL; skipped
otherwise (like the Docker sandbox suite).

Run locally against the embedded dev DB:
    TROVE_TEST_DATABASE_URL=postgres://trove:trove@127.0.0.1:54329/trove \
        node scripts/uv.mjs run pytest apps/worker/tests -m db
"""

from __future__ import annotations

import os
import threading
import uuid
from pathlib import Path
from typing import Any

import psycopg
import pytest
from psycopg.rows import dict_row

pytestmark = pytest.mark.db

REPO = Path(__file__).resolve().parents[3]
DEMO = REPO / "examples" / "demo" / "count-greater"
TEST_URL = os.environ.get("TROVE_TEST_DATABASE_URL", "").strip()


def _connect() -> psycopg.Connection[dict[str, Any]]:
    conn = psycopg.connect(TEST_URL, row_factory=dict_row)  # pyright: ignore[reportArgumentType]
    conn.autocommit = True
    return conn  # type: ignore[return-value]


@pytest.fixture
def db() -> Any:
    if not TEST_URL:
        pytest.skip("TROVE_TEST_DATABASE_URL not set")
    conn = _connect()
    try:
        conn.execute("select 1 from run limit 1")
    except psycopg.Error:
        conn.close()
        pytest.skip("test database has no run table (apply migrations first)")
    org = f"org_test_{uuid.uuid4().hex[:8]}"
    conn.execute("insert into organization (id, name, slug) values (%s, %s, %s)", (org, "T", org))
    conn.execute(
        "insert into project (id, org_id, name, slug) values (%s, %s, %s, %s)",
        (f"prj_{uuid.uuid4().hex[:8]}", org, "T", "t"),
    )
    yield conn, org
    # Cascade-clean everything owned by this test org.
    conn.execute("delete from organization where id = %s", (org,))
    conn.close()


def _seed_runs(conn: psycopg.Connection[dict[str, Any]], org: str, n: int, kind: str) -> list[str]:
    project = conn.execute("select id from project where org_id = %s", (org,)).fetchone()
    assert project is not None
    ids: list[str] = []
    for _ in range(n):
        row = conn.execute(
            "insert into run (org_id, project_id, source_kind, task_path, preset, seed, status) "
            "values (%s, %s, %s, %s, 'quick', 7, 'queued') returning id",
            (org, project["id"], kind, str(DEMO)),
        ).fetchone()
        assert row is not None
        ids.append(str(row["id"]))
    return ids


def test_concurrent_workers_claim_each_run_exactly_once(db: Any) -> None:
    from trove_worker.loop import drain_once

    conn, org = db
    run_ids = _seed_runs(conn, org, 3, "bundled")
    processed: list[int] = []

    def worker() -> None:
        wconn = _connect()
        try:
            processed.append(drain_once(wconn))
        finally:
            wconn.close()

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    # Every run executed exactly once (sum across workers == N; each run attempted once, succeeded).
    assert sum(processed) == len(run_ids)
    rows = conn.execute(
        "select status, attempts, public_cert_id from run where org_id = %s", (org,)
    ).fetchall()
    assert len(rows) == len(run_ids)
    assert all(r["status"] == "succeeded" for r in rows)
    assert all(r["attempts"] == 1 for r in rows)
    assert all(r["public_cert_id"] for r in rows)
    # A stored certificate verifies against its embedded key.
    cert = conn.execute(
        "select payload, signature, public_jwk from certificate where org_id = %s", (org,)
    ).fetchone()
    assert cert is not None
    from trove_engine.certify import verify_certificate

    ok, reason = verify_certificate(
        {"payload": cert["payload"], "signature": cert["signature"], "public_key": cert["public_jwk"]}
    )
    assert ok, reason


def test_upload_run_is_blocked_on_local_provider(db: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from trove_worker.loop import drain_once

    monkeypatch.delenv("TROVE_UNSAFE_LOCAL_UPLOADS", raising=False)
    conn, org = db
    _seed_runs(conn, org, 1, "upload")
    drain_once(conn)
    row = conn.execute("select status, error from run where org_id = %s", (org,)).fetchone()
    assert row is not None
    assert row["status"] == "blocked"
    assert "security boundary" in (row["error"] or "")


def test_superseded_worker_persist_is_fenced(db: Any) -> None:
    """A worker whose lease expired mid-run and whose run was re-claimed must not write its result:
    the ownership fence makes its persist a no-op, so no duplicate findings/certificates appear."""
    from trove_worker.loop import _persist_success, claim_one

    conn, org = db
    _seed_runs(conn, org, 1, "bundled")
    run_a = claim_one(conn)
    assert run_a is not None
    # Simulate run A's engine run outliving its lease, then a second worker re-claiming it.
    conn.execute(
        "update run set lease_expires_at = now() - interval '1 second' where id = %s", (run_a["id"],)
    )
    run_b = claim_one(conn)
    assert run_b is not None
    assert run_b["id"] == run_a["id"]  # B re-claimed the same run
    assert run_b["lease_expires_at"] != run_a["lease_expires_at"]  # with a new lease

    # A finishes late and tries to persist with its now-stale lease → must be discarded.
    fake_out = {
        "findings": [
            {
                "id": "F-A-1",
                "severity": "high",
                "class": "mutation",
                "technique": "t",
                "title": "x",
                "explanation": "y",
                "distinguishing_input": {"data": "1"},
            }
        ],
        "public_id": "cert_fence_test",
        "cert": {
            "payload": {"public_id": "cert_fence_test"},
            "signature": "sig",
            "public_key": {"kty": "OKP"},
        },
        "report": {},
        "verdict": "HACKABLE",
        "kill_rate": 0.5,
        "cost_usd": 0.0,
        "engine_version": "test",
    }
    _persist_success(conn, run_a, fake_out, run_a["lease_expires_at"])

    # Nothing from A was written: no cert, no findings, and the run is still B's (running).
    certs = conn.execute("select count(*)::int n from certificate where org_id = %s", (org,)).fetchone()
    assert certs is not None
    assert certs["n"] == 0
    finds = conn.execute("select count(*)::int n from finding where org_id = %s", (org,)).fetchone()
    assert finds is not None
    assert finds["n"] == 0
    row = conn.execute("select status from run where id = %s", (run_a["id"],)).fetchone()
    assert row is not None
    assert row["status"] == "running"
