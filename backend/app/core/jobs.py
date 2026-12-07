from __future__ import annotations

import logging
import threading
import traceback
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Optional

from sqlalchemy import text, func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.logging import configure_logging
from app.models.entities import Job, JobPriority, JobStatus

configure_logging()
logger = logging.getLogger("nexus.jobs")

__all__ = [
    "Job", "JobStatus", "JobPriority", "JobMetadata",
    "create_job", "update_job", "claim_next_job", "release_job",
    "run_job_inline", "run_job_async", "handle_job_failure",
    "dispatch_job", "get_job_status", "cancel_job", "request_cancel",
    "cleanup_stale_jobs", "get_queue_stats", "enforce_job_timeouts",
    "recover_abandoned_jobs", "list_failed_jobs", "retry_failed_job",
]


@dataclass
class JobMetadata:
    """Runtime metadata for job execution."""
    max_retries: int = 3
    retry_delay: float = 1.0  # seconds, exponential backoff
    timeout: float = 3600.0  # seconds
    priority: JobPriority = JobPriority.NORMAL
    idempotency_key: Optional[str] = None


# ── In-process worker registry ─────────────────────────────────────────────
_RUNNING: dict[str, threading.Thread] = {}
_RUNNING_LOCK = threading.Lock()
_WORKER_ID = uuid.uuid4().hex[:8]


# ── Job lifecycle ───────────────────────────────────────────────────────────
def create_job(
    db: Session,
    *,
    name: str,
    task: str,
    user_id: int | None,
    organization_id: str | None,
    payload: dict[str, Any] | None = None,
    metadata: JobMetadata | None = None,
) -> Job:
    """Create a new job with optional idempotency."""
    meta = metadata or JobMetadata()
    if meta.idempotency_key:
        existing = db.query(Job).filter(Job.idempotency_key == meta.idempotency_key).first()
        if existing:
            logger.info(f"Job with idempotency key {meta.idempotency_key} already exists: {existing.id}")
            return existing

    job = Job(
        id=uuid.uuid4().hex,
        name=name,
        task=task,
        payload=payload or {},
        status=JobStatus.QUEUED,
        priority=meta.priority,
        user_id=user_id,
        organization_id=organization_id,
        idempotency_key=meta.idempotency_key,
        max_retries=meta.max_retries,
        timeout_seconds=meta.timeout,
        created_at=datetime.now(timezone.utc).replace(tzinfo=None),
        scheduled_at=datetime.now(timezone.utc).replace(tzinfo=None),  # Immediately schedulable
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def update_job(db: Session, job_id: str, **fields) -> Job | None:
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        return None
    for k, v in fields.items():
        if hasattr(job, k):
            setattr(job, k, v)
    job.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    db.refresh(job)
    return job


def claim_next_job(db: Session, worker_id: str, max_jobs: int = 1) -> list[Job]:
    """Atomically claim the next queued jobs.

    SQLite uses ``UPDATE ... WHERE id IN (SELECT ...) RETURNING``; PostgreSQL
    uses ``SELECT ... FOR UPDATE SKIP LOCKED``. Both are atomic, so two
    workers can never claim the same job.
    """
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    # NOTE: SQLAlchemy persists SQLEnum members by name ("QUEUED"), while the
    # ORM accepts enum members — use .name for the raw-SQL paths.
    params = {
        "running": JobStatus.RUNNING.name,
        "queued": JobStatus.QUEUED.name,
        "worker_id": worker_id,
        "now": now,
        "limit": max_jobs,
    }
    if settings.is_sqlite:
        result = db.execute(text("""
            UPDATE jobs
            SET status = :running, worker_id = :worker_id, started_at = :now
            WHERE id IN (
                SELECT id FROM jobs
                WHERE status = :queued AND scheduled_at <= :now
                ORDER BY priority DESC, created_at ASC
                LIMIT :limit
            )
            RETURNING id
        """), params)
        job_ids = [row[0] for row in result]
        db.commit()
    else:
        result = db.execute(text("""
            UPDATE jobs
            SET status = :running, worker_id = :worker_id, started_at = :now
            WHERE id IN (
                SELECT id FROM jobs
                WHERE status = :queued AND scheduled_at <= :now
                ORDER BY priority DESC, created_at ASC
                LIMIT :limit
                FOR UPDATE SKIP LOCKED
            )
            RETURNING id
        """), params)
        job_ids = [row[0] for row in result]
        db.commit()

    if job_ids:
        return db.query(Job).filter(Job.id.in_(job_ids)).all()
    return []


def release_job(db: Session, job_id: str, worker_id: str) -> bool:
    """Release a job back to the queue (e.g., on worker shutdown)."""
    job = db.query(Job).filter(Job.id == job_id, Job.worker_id == worker_id).first()
    if not job:
        return False
    if job.status != JobStatus.RUNNING:
        return False
    job.status = JobStatus.QUEUED
    job.worker_id = None
    job.started_at = None
    job.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return True


def _mark_job_completed(db: Session, job_id: str, job: Job | None, result: Any) -> None:
    if job is not None and job.cancel_requested:
        update_job(db, job_id, status=JobStatus.CANCELLED, completed_at=datetime.now(timezone.utc).replace(tzinfo=None))
    else:
        update_job(
            db, job_id,
            status=JobStatus.COMPLETED,
            result=result if not isinstance(result, Exception) else None,
            completed_at=datetime.now(timezone.utc).replace(tzinfo=None),
            progress=100.0,
        )


def run_job_inline(job_id: str, fn: Callable[[dict[str, Any]], Any]) -> None:
    """Run a job synchronously in the current process (API mode)."""
    db = SessionLocal()
    try:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            logger.error(f"Job {job_id} not found for inline execution")
            return
        if job.status == JobStatus.CANCELLED or job.cancel_requested:
            return
        update_job(db, job_id, status=JobStatus.RUNNING, started_at=datetime.now(timezone.utc).replace(tzinfo=None), worker_id=_WORKER_ID)
        payload = job.payload or {}
        try:
            result = fn(payload)
            db.refresh(job)
            _mark_job_completed(db, job_id, job, result)
        except Exception as exc:
            logger.warning("Job %s failed: %s", job_id, exc)
            handle_job_failure(db, job_id, exc)
    finally:
        db.close()
        with _RUNNING_LOCK:
            _RUNNING.pop(job_id, None)


def run_job_async(job_id: str, fn: Callable[[dict[str, Any]], Any]) -> None:
    """Run a job in a background thread."""
    def _runner() -> None:
        db = SessionLocal()
        try:
            job = db.query(Job).filter(Job.id == job_id).first()
            if not job:
                return
            if job.status == JobStatus.CANCELLED or job.cancel_requested:
                update_job(db, job_id, status=JobStatus.CANCELLED, completed_at=datetime.now(timezone.utc).replace(tzinfo=None))
                return
            update_job(db, job_id, status=JobStatus.RUNNING, started_at=datetime.now(timezone.utc).replace(tzinfo=None), worker_id=_WORKER_ID)
            payload = job.payload or {}
            try:
                result = fn(payload)
                db.refresh(job)
                _mark_job_completed(db, job_id, job, result)
            except Exception as exc:
                logger.warning("Job %s failed: %s", job_id, exc)
                handle_job_failure(db, job_id, exc)
        finally:
            db.close()
            with _RUNNING_LOCK:
                _RUNNING.pop(job_id, None)

    thread = threading.Thread(target=_runner, daemon=True, name=f"job-{job_id}")
    with _RUNNING_LOCK:
        _RUNNING[job_id] = thread
    thread.start()


def handle_job_failure(db: Session, job_id: str, exc: Exception) -> None:
    """Handle a job failure with retry + exponential backoff.

    Idempotent: if the job is already CANCELLED or completed, it is a no-op.
    """
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job or job.status == JobStatus.CANCELLED:
        return

    job.retry_count += 1
    if job.retry_count < job.max_retries:
        # Exponential backoff, capped at 1 hour.
        delay = min(2 ** job.retry_count * 60, 3600)
        job.status = JobStatus.QUEUED
        job.worker_id = None
        job.started_at = None
        job.scheduled_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(seconds=delay)
        job.error = {
            "message": str(exc),
            "traceback": traceback.format_exc(),
            "retry_at": job.scheduled_at.isoformat(),
            "retry_count": job.retry_count,
        }
        logger.info(f"Job {job_id} scheduled for retry {job.retry_count + 1}/{job.max_retries} in {delay}s")
    else:
        job.status = JobStatus.FAILED
        job.error = {
            "message": str(exc),
            "traceback": traceback.format_exc(),
            "retry_count": job.retry_count,
            "max_retries_exceeded": True,
        }
        job.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
        logger.error(f"Job {job_id} failed permanently after {job.max_retries} retries")
    db.commit()


def dispatch_job(
    db: Session,
    *,
    name: str,
    task: str,
    fn: Callable[[dict[str, Any]], Any],
    user_id: int | None,
    organization_id: str | None,
    payload: dict[str, Any] | None = None,
    metadata: JobMetadata | None = None,
) -> Job:
    """Create and dispatch a job based on configuration."""
    job = create_job(db, name=name, task=task, user_id=user_id,
                     organization_id=organization_id, payload=payload, metadata=metadata)

    if settings.WORKER_INLINE:
        # Development / single-process mode: execute synchronously here.
        run_job_inline(job.id, fn)
    else:
        # Production: leave the job QUEUED; a separate worker process claims it
        # atomically via claim_next_job(). Do NOT also run it in-process.
        pass

    return job


def get_job_status(db: Session, job_id: str) -> dict[str, Any] | None:
    """Get detailed job status."""
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        return None
    return {
        "id": job.id,
        "name": job.name,
        "task": job.task,
        "status": job.status.value if hasattr(job.status, "value") else job.status,
        "progress": job.progress,
        "result": job.result,
        "error": job.error,
        "retry_count": job.retry_count,
        "max_retries": job.max_retries,
        "cancel_requested": job.cancel_requested,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        "worker_id": job.worker_id,
    }


def cancel_job(db: Session, job_id: str, user_id: int | None = None) -> bool:
    """Cancel a queued job, or request cancellation of a running job."""
    query = db.query(Job).filter(Job.id == job_id)
    if user_id is not None:
        query = query.filter(Job.user_id == user_id)
    job = query.first()
    if not job:
        return False
    if job.status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED, JobStatus.TIMED_OUT):
        return False
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if job.status == JobStatus.RUNNING:
        # Cooperative: the runner checks this flag before and after execution.
        job.cancel_requested = True
        job.updated_at = now
        db.commit()
        return True
    job.status = JobStatus.CANCELLED
    job.completed_at = now
    job.updated_at = now
    db.commit()
    return True


def request_cancel(db: Session, job_id: str) -> bool:
    """Set the cancel_requested flag without changing status (worker check)."""
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job or job.status != JobStatus.RUNNING:
        return False
    job.cancel_requested = True
    db.commit()
    return True


# ── Recovery / cleanup ─────────────────────────────────────────────────────
def enforce_job_timeouts(db: Session, grace_seconds: float = 30.0) -> int:
    """Mark RUNNING jobs as FAILED when they exceed their timeout.

    Called by the worker poll loop and on startup. Returns count failed.
    """
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    jobs = db.query(Job).filter(Job.status == JobStatus.RUNNING, Job.started_at.isnot(None)).all()
    failed = 0
    for job in jobs:
        timeout = job.timeout_seconds or 3600.0
        if (now - job.started_at).total_seconds() > timeout + grace_seconds:
            job.status = JobStatus.TIMED_OUT
            job.completed_at = now
            job.error = {
                "message": f"Job exceeded timeout of {timeout}s.",
                "error_id": None,
                "timeout": True,
            }
            failed += 1
    if failed:
        db.commit()
        logger.warning(f"Enforced timeout on {failed} job(s)")
    return failed


def recover_abandoned_jobs(db: Session) -> int:
    """Requeue RUNNING jobs whose worker is presumed dead.

    Grace is timeout + 5 minutes so legitimately long jobs are not duplicated.
    """
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    jobs = db.query(Job).filter(Job.status == JobStatus.RUNNING, Job.worker_id.isnot(None)).all()
    recovered = 0
    for job in jobs:
        timeout = (job.timeout_seconds or 3600.0) + 300  # 5 min grace
        if job.started_at is None or (now - job.started_at).total_seconds() > timeout:
            job.status = JobStatus.QUEUED
            job.worker_id = None
            job.started_at = None
            recovered += 1
    if recovered:
        db.commit()
        logger.info(f"Recovered {recovered} abandoned job(s)")
    return recovered


def cleanup_stale_jobs(db: Session, max_age_hours: int = 24) -> int:
    """Delete old completed/failed/cancelled jobs (retention policy)."""
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=max_age_hours)
    deleted = db.query(Job).filter(
        Job.status.in_([JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED, JobStatus.TIMED_OUT]),
        Job.completed_at < cutoff,
    ).delete(synchronize_session=False)
    db.commit()
    return deleted


def list_failed_jobs(db: Session, user_id: int | None = None, limit: int = 50) -> list[dict[str, Any]]:
    """List failed jobs for dead-letter review (audit trail is preserved)."""
    q = db.query(Job).filter(Job.status == JobStatus.FAILED)
    if user_id is not None:
        q = q.filter(Job.user_id == user_id)
    jobs = q.order_by(Job.completed_at.desc()).limit(limit).all()
    return [_job_view(j) for j in jobs]


def retry_failed_job(db: Session, job_id: str, user_id: int | None = None) -> Job | None:
    """Requeue a failed job (dead-letter retry path)."""
    job = db.query(Job).filter(Job.id == job_id, Job.status == JobStatus.FAILED).first()
    if not job:
        return None
    if user_id is not None and job.user_id != user_id:
        return None
    job.status = JobStatus.QUEUED
    job.completed_at = None
    job.started_at = None
    job.worker_id = None
    job.scheduled_at = datetime.now(timezone.utc).replace(tzinfo=None)
    job.error = None
    db.commit()
    return job


def _job_view(j: Job) -> dict[str, Any]:
    return {
        "id": j.id,
        "name": j.name,
        "task": j.task,
        "status": j.status.value if hasattr(j.status, "value") else j.status,
        "error": j.error,
        "completed_at": j.completed_at.isoformat() if j.completed_at else None,
    }


def get_queue_stats(db: Session) -> dict[str, Any]:
    """Get job queue statistics."""
    stats = db.query(Job.status, func.count(Job.id)).group_by(Job.status).all()
    return {
        "by_status": {s.value: c for s, c in stats},
        "total": sum(c for _, c in stats),
        "workers_active": len(_RUNNING),
    }
