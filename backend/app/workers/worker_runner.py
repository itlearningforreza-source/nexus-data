from __future__ import annotations

import argparse
import logging
import signal
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.core.database import init_db, SessionLocal
from app.core.jobs import (
    claim_next_job, run_job_inline, enforce_job_timeouts, recover_abandoned_jobs,
    JobStatus, get_queue_stats,
)
from app.core.logging import configure_logging

configure_logging()

logger = logging.getLogger("nexus.worker")

# Graceful shutdown flag
_shutdown = False


def _signal_handler(signum, frame):
    global _shutdown
    logger.info(f"Received signal {signum}, initiating graceful shutdown...")
    _shutdown = True


def poll_once(db, worker_id: str) -> int:
    """Claim and execute at most one job. Returns 1 if a job ran, else 0."""
    jobs = claim_next_job(db, worker_id, max_jobs=1)
    if not jobs:
        return 0

    job = jobs[0]
    logger.info(f"Claimed job {job.id} ({job.task})")
    run_job_inline(job.id, lambda payload: run_task(job.task, payload))
    return 1


def run_task(task: str, payload: dict) -> dict:
    """Dispatch a background job task to its handler (worker-side)."""
    if task == "ml_train":
        return _handle_ml_train(payload)
    if task == "report_generate":
        return _handle_report_generate(payload)
    if task == "data_export":
        return _handle_data_export(payload)
    if task == "demo_check":
        return {"ok": True}
    if task == "ping":
        return {"pong": True}
    if task == "cleanup":
        from app.core.jobs import cleanup_stale_jobs
        return {"deleted": cleanup_stale_jobs(SessionLocal())}
    logger.warning("Unknown task type: %s", task)
    raise ValueError(f"Unknown task type: {task}")


def _handle_ml_train(payload: dict) -> dict:
    from app.repositories.dataset_repo import load_dataset_df, get_dataset_for_user
    from app.services import ml as ml_service
    from app.models import MLModel, MLRun, Dataset
    from app.core.database import SessionLocal

    dataset_id = payload.get("dataset_id")
    target = payload.get("target")
    features = payload.get("features")
    task = payload.get("task")
    algorithms = payload.get("algorithms")
    test_size = payload.get("test_size", 0.25)
    user_id = payload.get("user_id")

    if not dataset_id or not target:
        raise ValueError("dataset_id and target are required")

    db = SessionLocal()
    try:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not ds:
            raise ValueError(f"Dataset {dataset_id} not found")
        # Tenant isolation: a job may only run against datasets owned by the
        # job's user.
        if user_id is not None:
            from app.repositories.dataset_repo import get_dataset_for_user
            ds = get_dataset_for_user(db, dataset_id, user_id)
        df = load_dataset_df(ds)
        ds_id = ds.id
    finally:
        db.close()

    result = ml_service.run_ml(df, target=target, features=features, task=task,
                               algorithms=algorithms, test_size=test_size)

    db = SessionLocal()
    try:
        model = MLModel(dataset_id=ds_id, name=f"Model on {target}", task=result["task"],
                        target=target, metrics=result.get("best_metrics", {}),
                        feature_importance=result.get("feature_importance", []),
                        path="auto")
        db.add(model)
        db.commit()
        db.refresh(model)
        for r in result.get("models", []):
            db.add(MLRun(model_id=model.id, algorithm=r.get("algorithm", ""), metrics=r.get("metrics", {}),
                         config={"target": target}, duration_ms=r.get("duration_ms", 0)))
        db.commit()
        return {"model_id": model.id, "result": result}
    finally:
        db.close()


def _handle_report_generate(payload: dict) -> dict:
    """Generate a simple HTML report from a dataset or SQL result.

    Produces a real artifact using the export service; never a placeholder.
    """
    from app.services import export as export_service
    from app.repositories.dataset_repo import get_dataset_for_user, load_dataset_df
    from app.models import Dataset
    from app.core.database import SessionLocal

    dataset_id = payload.get("dataset_id")
    name = payload.get("name") or "Report"
    db = SessionLocal()
    try:
        if dataset_id:
            ds = get_dataset_for_user(db, dataset_id, _uid)
            df = load_dataset_df(ds)
            summary = {"name": ds.name, "row_count": len(df), "columns": list(df.columns)}
        else:
            df = None
            summary = {"name": name, "row_count": 0, "columns": []}
    finally:
        db.close()

    sections_html = [
        f"<h2>{_html.escape(str(summary['name']))}</h2>",
        f"<table><tr><th>Rows</th><td>{summary['row_count']:,}</td></tr>"
        f"<tr><th>Columns</th><td>{len(summary['columns'])}</td></tr></table>",
    ]
    path, fname = export_service.report_export_html(
        {"name": summary["name"], "generated_at": datetime.now(timezone.utc).replace(tzinfo=None).isoformat()},
        sections_html, user_id=_uid,
    )
    return {"report_file": fname, "report_path": str(path), **summary}


def _handle_data_export(payload: dict) -> dict:
    """Export a dataset or SQL result to a real file via the export service."""
    from app.services import export as export_service
    from app.repositories.dataset_repo import get_dataset_for_user, load_dataset_df
    from app.models import Dataset
    from app.core.database import SessionLocal

    fmt = payload.get("format") or "csv"
    dataset_id = payload.get("dataset_id")
    db = SessionLocal()
    try:
        if not dataset_id:
            raise ValueError("dataset_id is required for data_export")
        ds = get_dataset_for_user(db, dataset_id, payload.get("user_id"))
        df = load_dataset_df(ds)
        limit = payload.get("limit")
        if limit:
            df = df.head(int(limit))
    finally:
        db.close()

    path, fname = export_service.export_dataframe(df, fmt, user_id=payload.get("user_id"))
    return {"file": fname, "path": str(path), "rows": int(len(df))}


def main() -> None:
    parser = argparse.ArgumentParser(description="Nexus Data worker")
    parser.add_argument("--poll", type=float, default=2.0, help="seconds between polls")
    parser.add_argument("--worker-id", type=str, default=None, help="Worker identifier")
    parser.add_argument("--max-jobs", type=int, default=1, help="Max concurrent jobs")
    parser.add_argument("--cleanup-interval", type=float, default=3600.0, help="Cleanup interval seconds")
    parser.add_argument("--recovery-interval", type=float, default=60.0, help="Job recovery interval seconds")
    args = parser.parse_args()

    signal.signal(signal.SIGTERM, _signal_handler)
    signal.signal(signal.SIGINT, _signal_handler)

    worker_id = args.worker_id or str(uuid.uuid4().hex[:8])
    logger.info(f"Worker {worker_id} starting (poll {args.poll}s, max_jobs {args.max_jobs})")

    settings.ensure_dirs()
    init_db()

    # Recover jobs from dead workers on startup.
    db = SessionLocal()
    try:
        recovered = recover_abandoned_jobs(db)
        if recovered:
            logger.info(f"Recovered {recovered} abandoned jobs on startup")
    finally:
        db.close()

    last_cleanup = time.time()
    last_recovery = time.time()

    while not _shutdown:
        db = SessionLocal()
        try:
            processed = 0
            for _ in range(args.max_jobs):
                if _shutdown:
                    break
                processed += poll_once(db, worker_id)

            # Enforce timeouts on our own stuck jobs.
            enforce_job_timeouts(db)

            if not processed:
                time.sleep(args.poll)

            # Periodic recovery of jobs abandoned by other workers.
            if time.time() - last_recovery > args.recovery_interval:
                recover_abandoned_jobs(db)
                last_recovery = time.time()

            # Periodic cleanup
            if time.time() - last_cleanup > args.cleanup_interval:
                from app.core.jobs import cleanup_stale_jobs
                cleanup_stale_jobs(db)
                last_cleanup = time.time()
        except Exception as exc:
            logger.warning("Worker poll error: %s", exc)
            time.sleep(args.poll)
        finally:
            db.close()

    logger.info(f"Worker {worker_id} shutting down gracefully")
    sys.exit(0)


if __name__ == "__main__":
    main()
