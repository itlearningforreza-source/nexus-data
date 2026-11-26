# Database Schema

Primary metadata store: PostgreSQL (Docker) or SQLite (local dev). Analytical data is stored as Parquet in `storage/canonical/` (not in the database).

## Core tables

| Table | Key columns | Notes |
|---|---|---|
| `users` | id (int pk), email (unique, indexed), name, password_hash, is_active, is_verified, last_login | password_hash: PBKDF2 format |
| `organizations` | id (string pk), name, slug (unique) | |
| `organization_users` | organization_id + user_id (composite pk), role | |
| `workspaces` | id, name, organization_id | |
| `projects` | id, name, description, owner_id (FK users), organization_id, is_archived, is_favorite | Tenant boundary |
| `datasets` | id, project_id (FK), name, description, source_type, original_filename, file_id (unique), format, version, row_count, column_count, size_bytes, quality_score, tags, owner_id, is_favorite | |
| `dataset_versions` | id, dataset_id (FK), version, file_id, row_count, column_count, change_note, created_by_id | Audit trail of data changes |
| `dataset_columns` | id, dataset_id (FK), name, index, data_type, semantic_type, nullable, description | |
| `transformations` | id, dataset_id (FK), name, steps (JSON), version_after, created_by_id | |
| `queries` | id, project_id, dataset_id, sql (text), is_saved, name, user_id, execution_time_ms, row_count | Saved SQL queries |
| `charts` | id, project_id, dataset_id, name, chart_type, config, data | |
| `dashboards` + `dashboard_elements` | | |
| `analyses` | id, dataset_id (FK), kind, config, result | |
| `ml_models` | id, dataset_id (FK), name, task, target, metrics, feature_importance, path, is_favorite | |
| `ml_runs` | id, model_id (FK), algorithm, metrics, config, duration_ms | |
| `notebooks` + `notebook_cells` | | Code/markdown cells with outputs |
| `reports` + `report_elements` | | |
| `ai_conversations` + `ai_messages` | | AI chat sessions |
| `audit_logs` | id, user_id, organization_id, action, resource, resource_id, detail, created_at | Immutable-ish audit trail |
| `jobs` | id, name, task, payload (JSON), status, priority, progress, result, error, user_id, organization_id, idempotency_key (unique), retry_count, max_retries, started_at, completed_at, created_at, updated_at, scheduled_at, timeout_seconds, worker_id, resource_memory_mb, resource_cpu_percent, cancel_requested | See `app/core/jobs.py` |
| `favorites` | id, user_id, resource_type, resource_id, created_at | |
| `sql_snippets` | id, user_id, name, sql, description | |
| `history_entries` | id, user_id, project_id, action, resource, resource_id, label, detail | |

## Migrations

- `backend/alembic/versions/001_initial.py` — schema from commit 97f961d.
- `backend/alembic/versions/002_jobs_lifecycle.py` — adds missing `jobs` columns (priority, idempotency_key, retry_count, max_retries, scheduled_at, timeout_seconds, worker_id, resource_*, cancel_requested) + indexes. Idempotent (skips existing columns/indexes).

Local dev runs `Base.metadata.create_all` (no-op if tables exist). Production expects `alembic upgrade head` before deploy.

## Indexes

- `users.email` (unique, indexed).
- `datasets.file_id` (unique), `datasets.project_id` (indexed).
- `projects.owner_id`, `projects.organization_id`.
- `jobs`: `ix_jobs_status_priority_created`, `ix_jobs_scheduled_status`, `ix_jobs_idempotency_key`, FKs indexed.
- `audit_logs`: action/created_at/user_id indexed.

## Deviations from 001 (ALTER TABLE migration 002)

- `002_jobs_lifecycle` adds the lifecycle columns listed above and two indexes; downgrade supported.
- Never delete data via migrations; backups via `docker-compose.yml` `postgres_data` volume.

## Storage layout (not the DB)

- `storage/canonical/*.parquet` — versioned data files.
- `storage/incoming/*` — uploaded files (validation path).
- `cache/profile_<id>_v<ver>.json` — cached profiles.
- `exports/*` — exported files.

## Connection management

- PostgreSQL: SQLAlchemy pool, `pool_pre_ping=True`, `pool_recycle=3600`, readiness probe (`SELECT 1`).
- SQLite: WAL journal mode, `busy_timeout=5000`, `PRAGMA foreign_keys=ON`, `check_same_thread=False`.

## Tenant model

Projects are the tenant boundary (`projects.owner_id`). Visibility rules: users see projects they own (or with `owner_id IS NULL`); datasets/datasets lists are filtered accordingly; `get_dataset_for_user` returns 404/403 across owners (verified by `tests/test_tenant_isolation.py`).
