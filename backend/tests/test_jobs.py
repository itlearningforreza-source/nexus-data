"""Job lifecycle tests: claiming, retries, timeouts, cancellation, recovery."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.core.database import SessionLocal
from app.core.jobs import (
    Job, JobMetadata, JobPriority, JobStatus,
    cancel_job, claim_next_job, create_job, dispatch_job, enforce_job_timeouts,
    get_job_status, handle_job_failure, list_failed_jobs, recover_abandoned_jobs,
    release_job, request_cancel, retry_failed_job, run_job_inline, update_job,
)


@pytest.fixture()
def db():
    from app.core.database import SessionLocal, init_db
    init_db()  # ensure tables exist in the test database
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def _create(db, **kwargs):
    defaults = dict(name="test job", task="ping", user_id=None, organization_id=None)
    defaults.update(kwargs)
    return create_job(db, **defaults)


# ── Creation & claiming ─────────────────────────────────────────────────────
def test_create_job_starts_queued(db):
    job = _create(db)
    assert job.status == JobStatus.QUEUED
    assert job.progress == 0.0
    assert job.retry_count == 0


def test_claim_next_job_is_atomic_and_marks_running(db):
    job = _create(db)
    claimed = claim_next_job(db, "worker-1", 1)
    assert [j.id for j in claimed] == [job.id]
    assert job.status == JobStatus.RUNNING
    assert job.worker_id == "worker-1"
    assert job.started_at is not None

    # Second claim gets nothing (same worker or another)
    assert claim_next_job(db, "worker-1", 1) == []
    assert claim_next_job(db, "worker-2", 1) == []


def test_claim_respects_priority_order(db):
    low = _create(db, name="low", metadata=JobMetadata(priority=JobPriority.LOW))
    high = _create(db, name="high", metadata=JobMetadata(priority=JobPriority.HIGH))
    # The highest-priority queued job must be claimed first.
    claimed = claim_next_job(db, "w", 1)
    assert [j.id for j in claimed] == [high.id]
    db.expire_all()
    assert high.status == JobStatus.RUNNING
    assert low.status == JobStatus.QUEUED
    # Releasing the high job makes it claimable again; with capacity 5 both the
    # high and the low-priority jobs are now claimable.
    assert release_job(db, high.id, "w") is True
    claimed2 = claim_next_job(db, "w2", 5)
    assert low.id in [j.id for j in claimed2]


def test_claim_respects_scheduled_at(db):
    job = _create(db)
    job.scheduled_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)
    db.commit()
    assert claim_next_job(db, "w", 1) == []


def test_release_job_returns_to_queue(db):
    job = _create(db)
    claim_next_job(db, "w", 1)
    assert release_job(db, job.id, "w") is True
    assert job.status == JobStatus.QUEUED
    assert job.worker_id is None
    # Can be claimed again
    assert [j.id for j in claim_next_job(db, "w", 1)] == [job.id]


# ── Execution & retries ─────────────────────────────────────────────────────
def test_run_job_inline_success(db):
    job = _create(db)
    def fn(payload):
        return {"echo": payload.get("x")}
    run_job_inline(job.id, fn)
    db.expire_all()
    job = db.query(Job).filter(Job.id == job.id).first()
    assert job.status == JobStatus.COMPLETED
    assert job.result == {"echo": None}
    assert job.completed_at is not None
    assert job.progress == 100.0


def test_run_job_inline_failure_increments_retry_count(db):
    job = _create(db, metadata=JobMetadata(max_retries=2))
    calls = []
    def fn(payload):
        calls.append(1)
        raise RuntimeError("boom")
    run_job_inline(job.id, fn)
    db.expire_all()
    job = db.query(Job).filter(Job.id == job.id).first()
    assert job.status == JobStatus.QUEUED
    assert job.retry_count == 1
    assert job.scheduled_at is not None  # retry scheduled in the future


def test_job_fails_after_max_retries(db):
    job = _create(db, metadata=JobMetadata(max_retries=1))
    def fn(payload):
        raise RuntimeError("boom")
    run_job_inline(job.id, fn)
    db.expire_all()
    job = db.query(Job).filter(Job.id == job.id).first()
    assert job.status == JobStatus.FAILED
    assert job.retry_count >= 1
    assert job.completed_at is not None


def test_handle_job_failure_noop_on_cancelled(db):
    job = _create(db)
    job.status = JobStatus.CANCELLED
    db.commit()
    handle_job_failure(db, job.id, RuntimeError("late failure"))
    assert job.status == JobStatus.CANCELLED


def test_dispatch_job_inline_executes_now(db):
    flag = []
    job = dispatch_job(
        db, name="d", task="ping", fn=lambda p: flag.append(1),
        user_id=None, organization_id=None,
    )
    assert flag == [1]
    db.expire_all()
    job = db.query(Job).filter(Job.id == job.id).first()
    assert job.status == JobStatus.COMPLETED


# ── Cancellation ────────────────────────────────────────────────────────────
def test_cancel_queued_job(db):
    job = _create(db)
    assert cancel_job(db, job.id) is True
    assert job.status == JobStatus.CANCELLED


def test_cancel_running_job_sets_flag(db):
    job = _create(db)
    claim_next_job(db, "w", 1)
    assert cancel_job(db, job.id) is True
    assert job.cancel_requested is True
    assert job.status == JobStatus.RUNNING


def test_cancel_terminal_job_is_noop(db):
    job = _create(db)
    job.status = JobStatus.COMPLETED
    db.commit()
    assert cancel_job(db, job.id) is False


def test_request_cancel(db):
    job = _create(db)
    claim_next_job(db, "w", 1)
    assert request_cancel(db, job.id) is True
    job2 = db.query(Job).filter(Job.id == job.id).first()
    assert job2.cancel_requested is True


# ── Timeouts & recovery ─────────────────────────────────────────────────────
def test_enforce_job_timeouts_marks_expired_running_job_timed_out(db):
    job = _create(db, metadata=JobMetadata(timeout=60.0))
    claim_next_job(db, "w", 1)
    job.started_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=120)
    db.commit()
    assert enforce_job_timeouts(db) == 1
    # A job exceeding its timeout is TIMED_OUT, distinct from FAILED.
    assert job.status == JobStatus.TIMED_OUT
    assert job.completed_at is not None


def test_enforce_job_timeouts_keeps_fresh_job(db):
    job = _create(db, metadata=JobMetadata(timeout=3600.0))
    claim_next_job(db, "w", 1)
    job.started_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=10)
    db.commit()
    assert enforce_job_timeouts(db) == 0
    assert job.status == JobStatus.RUNNING


def test_recover_abandoned_jobs_requeues_stale_running(db):
    job = _create(db)
    job.status = JobStatus.RUNNING
    job.worker_id = "dead-worker"
    job.started_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=2)
    db.commit()
    assert recover_abandoned_jobs(db) == 1
    assert job.status == JobStatus.QUEUED
    assert job.worker_id is None


def test_recover_abandoned_jobs_keeps_fresh_running(db):
    job = _create(db)
    job.status = JobStatus.RUNNING
    job.worker_id = "live-worker"
    job.started_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
    db.commit()
    assert recover_abandoned_jobs(db) == 0
    assert job.status == JobStatus.RUNNING


# ── Dead letter ─────────────────────────────────────────────────────────────
def test_list_failed_jobs_and_retry(db):
    job = _create(db, metadata=JobMetadata(max_retries=0))
    job.status = JobStatus.FAILED
    job.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()

    failed = list_failed_jobs(db)
    assert any(f["id"] == job.id for f in failed)

    assert retry_failed_job(db, job.id) is not None
    assert job.status == JobStatus.QUEUED
    assert retry_failed_job(db, "nonexistent") is None


def test_get_job_status_includes_cancel_requested(db):
    job = _create(db)
    status = get_job_status(db, job.id)
    assert status["id"] == job.id
    assert status["status"] == JobStatus.QUEUED.value
    assert status["cancel_requested"] is False


# ── Idempotency ─────────────────────────────────────────────────────────────
def test_idempotency_key_returns_same_job(db):
    key = f"idem-{datetime.now(timezone.utc).replace(tzinfo=None).isoformat()}-{id(object())}"
    j1 = _create(db, metadata=JobMetadata(idempotency_key=key))
    j2 = _create(db, metadata=JobMetadata(idempotency_key=key))
    assert j1.id == j2.id


# ── Queue stats ─────────────────────────────────────────────────────────────
def test_get_queue_stats_counts_statuses(db):
    from app.core.jobs import get_queue_stats
    before = get_queue_stats(db)
    job = _create(db)
    after = get_queue_stats(db)
    assert after["by_status"].get(JobStatus.QUEUED.value, 0) == before["by_status"].get(JobStatus.QUEUED.value, 0) + 1
