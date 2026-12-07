"""Auth hardening: persistent token/session version.

Adds ``users.token_version`` (default 0) so that token revocation survives
process restarts and works across workers. Bumping it invalidates all
previously issued JWTs for the user (logout, password change, ...).

Revision ID: 003_auth_hardening
Revises: 002_jobs_lifecycle
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "003_auth_hardening"
down_revision = "002_jobs_lifecycle"
branch_labels = None
depends_on = None


def _has_column(inspector, table, column) -> bool:
    return column in [c["name"] for c in inspector.get_columns(table)]


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("users"):
        return
    if not _has_column(inspector, "users", "token_version"):
        op.add_column(
            "users",
            sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"),
        )
        # Ensure existing rows get 0 (some backends leave NULL on add).
        op.execute("UPDATE users SET token_version = 0 WHERE token_version IS NULL")


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if inspector.has_table("users") and _has_column(inspector, "users", "token_version"):
        op.drop_column("users", "token_version")
