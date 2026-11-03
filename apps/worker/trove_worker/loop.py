"""Worker loop: claim queued runs with FOR UPDATE SKIP LOCKED and execute them.

Claiming is a single UPDATE … WHERE id = (SELECT … FOR UPDATE SKIP LOCKED LIMIT 1), so the row lock
is taken and released in one statement; the claim stamps a lease and captures it. A crashed worker's
run is reclaimed once its lease expires. The finalizing writes are fenced on that lease: the persist/
mark transaction re-selects the run FOR UPDATE and proceeds only if it is still `running` with the
same lease. So a worker whose lease expired mid-run (and whose run was re-claimed by another worker)
discards its result instead of writing duplicate findings/certificates — the run is finalized exactly
once even when two workers overlap. After MAX_ATTEMPTS the run is no longer reclaimed.

Safety: a run with source_kind='upload' carries untrusted code. Running it on the local provider is
not a security boundary, so such a run is marked `blocked` unless TROVE_UNSAFE_LOCAL_UPLOADS=1 is set
(and then only behind a loud banner). Bundled runs point at first-party tasks in this repo.
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg
from psycopg.types.json import Json

from trove_worker.db import connect

log = logging.getLogger("trove.worker")

LEASE_SECONDS = 600
POLL_SECONDS = 2.0
MAX_ATTEMPTS = 5  # stop reclaiming a run that keeps crashing the worker (hard crash can't persist)

_CLAIM_SQL = """
update "run" set
  status = 'running', started_at = now(), attempts = attempts + 1,
  lease_expires_at = now() + make_interval(secs => %(lease)s)
where id = (
  select id from "run"
  where (status = 'queued' or (status = 'running' and lease_expires_at < now()))
    and attempts < %(max_attempts)s
  order by created_at
  for update skip locked
  limit 1
)
returning id, org_id, project_id, source_kind, task_path, preset, seed, lease_expires_at;
"""


def claim_one(conn: psycopg.Connection[dict[str, Any]]) -> dict[str, Any] | None:
    """Atomically claim one runnable run (queued, or running with an expired lease). Returns the row
    (including the stamped `lease_expires_at`, the ownership token) or None when the queue is empty."""
    cur = conn.execute(_CLAIM_SQL, {"lease": LEASE_SECONDS, "max_attempts": MAX_ATTEMPTS})
    return cur.fetchone()


def _still_owned(conn: psycopg.Connection[dict[str, Any]], run_id: str, lease: Any) -> bool:
    """Inside a transaction: lock the run row and confirm this worker still owns it (running, with
    the same lease it was claimed with). A re-claim by another worker sets a different lease, so a
    superseded worker sees False and must not write."""
    row = conn.execute(
        'select status, lease_expires_at from "run" where id = %s for update', (run_id,)
    ).fetchone()
    return bool(row) and row["status"] == "running" and row["lease_expires_at"] == lease


def _resolve_task_path(task_path: str) -> Path:
    p = Path(task_path)
    return p if p.is_absolute() else (Path.cwd() / p)


def _execute_engine(run: dict[str, Any]) -> dict[str, Any]:
    """Run the engine on a bundled task and return the fields to persist. Runs OUTSIDE any DB
    transaction (no lock held). Imports are local so the worker starts even if the engine is absent."""
    from trove_engine.adapters.native import load_task
    from trove_engine.certify import build_payload, load_or_create_dev_key, sign_payload
    from trove_engine.model import RunConfig
    from trove_engine.orchestrator import build_engine_context, run_task
    from trove_engine.report.build import build_report
    from trove_engine.scoring import kill_rate
    from trove_engine.version import ENGINE_VERSION

    task_dir = _resolve_task_path(run["task_path"])
    task = load_task(task_dir)
    # Bundled tasks are first-party and reviewed, so local execution is allowed.
    config = RunConfig(preset=run["preset"], seed=run["seed"], unsafe_local=True)
    ctx = build_engine_context(config)
    result = run_task(task, config, ctx)
    report = build_report(
        [result],
        run_id=f"run_{uuid.uuid4().hex[:12]}",
        created_at=datetime.now(UTC).isoformat(),
        seed=run["seed"],
        sandbox_provider=ctx.provider.name,
        sandbox_secure=ctx.provider.secure,
        sandbox_notes=ctx.provider.notes(),
        models={},
        llm_provider=ctx.llm.name if ctx.llm else None,
        budget_preset=run["preset"],
        cost_usd=result.cost_usd,
        duration_s=result.duration_s,
        attacks_run=list(result.attacks_run),
        attacks_skipped=[(s.attack, s.reason) for s in result.attacks_skipped],
        label=result.task.name,
    )
    rate = kill_rate([r for r in result.results if r.candidate.id != "R"])
    private, key_id = load_or_create_dev_key()
    public_id = f"cert_{uuid.uuid4().hex[:16]}"
    payload = build_payload(public_id=public_id, report=report, issued_at=datetime.now(UTC), key_id=key_id)
    cert = sign_payload(payload, private).to_dict()
    return {
        "report": report,
        "verdict": result.verdict,
        "kill_rate": rate,
        "cost_usd": result.cost_usd,
        "engine_version": ENGINE_VERSION,
        "findings": report["tasks"][0]["findings"],
        "public_id": public_id,
        "cert": cert,
    }


def _persist_success(
    conn: psycopg.Connection[dict[str, Any]], run: dict[str, Any], out: dict[str, Any], lease: Any
) -> None:
    with conn.transaction():
        if not _still_owned(conn, run["id"], lease):
            log.warning("run %s was re-claimed by another worker; discarding this result", run["id"])
            return
        for f in out["findings"]:
            dist = (f.get("distinguishing_input") or {}).get("data")
            conn.execute(
                'insert into "finding" (org_id, run_id, finding_key, severity, attack_class, '
                "technique, title, explanation, distinguishing_input) "
                "values (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    run["org_id"],
                    run["id"],
                    f.get("id", ""),
                    f["severity"],
                    f["class"],
                    f["technique"],
                    f["title"],
                    f["explanation"],
                    dist,
                ),
            )
        conn.execute(
            'insert into "certificate" (org_id, run_id, public_id, payload, signature, public_jwk) '
            "values (%s, %s, %s, %s, %s, %s)",
            (
                run["org_id"],
                run["id"],
                out["public_id"],
                Json(out["cert"]["payload"]),
                out["cert"]["signature"],
                Json(out["cert"]["public_key"]),
            ),
        )
        conn.execute(
            'update "run" set status = %s, report = %s, verdict = %s, kill_rate = %s, cost_usd = %s, '
            "engine_version = %s, public_cert_id = %s, finished_at = now(), lease_expires_at = null "
            "where id = %s",
            (
                "succeeded",
                Json(out["report"]),
                out["verdict"],
                out["kill_rate"],
                out["cost_usd"],
                out["engine_version"],
                out["public_id"],
                run["id"],
            ),
        )


def _mark(
    conn: psycopg.Connection[dict[str, Any]],
    run_id: str,
    status: str,
    lease: Any,
    error: str | None = None,
) -> None:
    with conn.transaction():
        if not _still_owned(conn, run_id, lease):
            log.warning("run %s was re-claimed by another worker; not marking %s", run_id, status)
            return
        conn.execute(
            'update "run" set status = %s, error = %s, finished_at = now(), lease_expires_at = null '
            "where id = %s",
            (status, error, run_id),
        )


def process_run(conn: psycopg.Connection[dict[str, Any]], run: dict[str, Any]) -> str:
    """Execute one claimed run and persist the outcome. Returns the final status."""
    lease = run["lease_expires_at"]  # ownership token captured at claim; fences the finalizing writes
    if run["source_kind"] == "upload" and os.environ.get("TROVE_UNSAFE_LOCAL_UPLOADS") != "1":
        _mark(
            conn,
            run["id"],
            "blocked",
            lease,
            "uploaded tasks are untrusted; the local provider is not a security boundary. Run under "
            "Docker, or set TROVE_UNSAFE_LOCAL_UPLOADS=1 to allow local execution (dev only).",
        )
        log.warning("run %s blocked: upload not run on the local provider", run["id"])
        return "blocked"
    if run["source_kind"] == "upload":
        log.warning(
            "=== RUNNING UNTRUSTED UPLOAD ON THE LOCAL PROVIDER (TROVE_UNSAFE_LOCAL_UPLOADS=1). "
            "This is NOT a security boundary. Dev only. ==="
        )
    try:
        out = _execute_engine(run)
    except Exception as exc:
        log.exception("run %s failed", run["id"])
        _mark(conn, run["id"], "failed", lease, f"{type(exc).__name__}: {exc}")
        return "failed"
    _persist_success(conn, run, out, lease)
    log.info("run %s succeeded: %s, kill %.0f%%", run["id"], out["verdict"], out["kill_rate"] * 100)
    return "succeeded"


def drain_once(conn: psycopg.Connection[dict[str, Any]]) -> int:
    """Claim and process runs until the queue is empty. Returns how many this worker processed."""
    processed = 0
    while True:
        run = claim_one(conn)
        if run is None:
            return processed
        process_run(conn, run)
        processed += 1


def run_forever(poll_seconds: float = POLL_SECONDS) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    from trove_worker.db import database_url

    if not database_url():
        log.info("worker idle: DATABASE_URL not set")
        while True:
            time.sleep(poll_seconds)
    conn = connect()
    log.info("worker started; polling for runs every %.1fs", poll_seconds)
    while True:
        try:
            if drain_once(conn) == 0:
                time.sleep(poll_seconds)
        except Exception:
            log.exception("worker loop error; reconnecting in %.1fs", poll_seconds)
            time.sleep(poll_seconds)
            conn = connect()
