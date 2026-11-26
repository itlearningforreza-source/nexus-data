"""Jobs lifecycle migration.

Brings the ``jobs`` table schema up to the current model definition:
- job lifecycle columns added during the 2.x rework (priority, idempotency,
  retry, timeout, scheduling, worker identity, resource usage, cancel flag)
- indexes for priority ordering and scheduled jobs

Revision ID: 002_jobs_lifecycle
Revises: 001_initial
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "002_jobs_lifecycle"
down_revision = "001_initial"
branch_labels = None
depends_on = None


def _has_column(inspector, table, column) -> bool:
    return column in [c["name"] for c in inspector.get_columns(table)]


def _has_index(inspector, table, index_name) -> bool:
    return any(ix["name"] == index_name for ix in inspector.get_indexes(table))


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("jobs"):
        # Fresh databases get the full schema from 001 + the models; nothing to add.
        return

    new_cols = {
        "priority": sa.Integer(),
        "idempotency_key": sa.String(64),
        "retry_count": sa.Integer(),
        "max_retries": sa.Integer(),
        "scheduled_at": sa.DateTime(),
        "timeout_seconds": sa.Float(),
        "worker_id": sa.String(32),
        "resource_memory_mb": sa.Integer(),
        "resource_cpu_percent": sa.Float(),
        "cancel_requested": sa.Boolean(),
    }
    defaults = {
        "priority": 50,
        "retry_count": 0,
        "max_retries": 3,
        "timeout_seconds": 3600.0,
        "cancel_requested": False,
    }
    for col_name, col_type in new_cols.items():
        if not _has_column(inspector, "jobs", col_name):
            kwargs = {"nullable": True}
            if col_name in defaults:
                kwargs["server_default"] = sa.text(str(defaults[col_name]))
            op.add_column("jobs", sa.Column(col_name, col_type, **kwargs))

    # Backfill scheduled_at/timeout for legacy rows
    op.execute(
        "UPDATE jobs SET scheduled_at = COALESCE(scheduled_at, created_at), "
        "timeout_seconds = COALESCE(timeout_seconds, 3600.0) "
        "WHERE status = 'queued' AND scheduled_at IS NULL"
    )

    if not _has_index(inspector, "jobs", "ix_jobs_status_priority_created"):
        op.create_index("ix_jobs_status_priority_created", "jobs", ["status", "priority", "created_at"])
    if not _has_index(inspector, "jobs", "ix_jobs_scheduled_status"):
        op.create_index("ix_jobs_scheduled_status", "jobs", ["scheduled_at", "status"])

    inspector = sa.inspect(op.get_bind())
    if not any(
        idx["unique"] and "idempotency_key" in idx["column_names"]
        for idx in inspector.get_indexes("jobs")
    ):
        try:
            op.create_index("ix_jobs_idempotency_key", "jobs", ["idempotency_key"], unique=True)
        except Exception:
            # SQLite may not allow creating an index on NULLs duplicated; ignore.
            pass


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    drop_cols = [
        "cancel_requested", "resource_cpu_percent", "resource_memory_mb",
        "worker_id", "timeout_seconds", "scheduled_at", "max_retries", "retry_count",
        "idempotency_key", "priority",
    ]
    for idx_name in ("ix_jobs_idempotency_key", "ix_jobs_scheduled_status", "ix_jobs_status_priority_created"):
        if _has_index(inspector, "jobs", idx_name):
            op.drop_index(idx_name, table_name="jobs")
    for col_name in drop_cols:
        if _has_column(inspector, "jobs", col_name):
            op.drop_column("jobs", col_name)
