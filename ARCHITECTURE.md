# Architecture

Nexus Data is a local-first workspace with a FastAPI backend, a React/Vite frontend, and a standalone worker process.

## Layered structure (backend)

```
main.py                     # FastAPI app: routes, middleware (rate limit, CSP, CSRF, CORS), health
backend/app/
  api/endpoints/            # 16 endpoint modules (auth, users, projects, datasets, sql,
                            #   charts, dashboards, statistics, ml, notebooks, ai, reports,
                            #   spreadsheets, misc/export/jobs/search, misc)
  api/deps.py               # get_current_user / get_optional_user (cookie + bearer, revocation)
  app/core/
    config.py               # Settings (env-based), production validation
    database.py             # SQLAlchemy engine/session; SQLite pragmas (WAL, FK, busy_timeout)
    security.py             # PBKDF2, JWT, CSRF, cookie helpers, rate limit, revocation
    jobs.py                 # Job lifecycle (create/claim/run/retry/timeout/cancel/recover)
    errors.py               # Structured error hierarchy (AppError subclasses)
    logging.py              # Structured JSON logging
  app/models/entities.py    # SQLAlchemy ORM models (organizations, users, projects, datasets, ...)
  app/repositories/         # Data access helpers (tenant checks, loaders)
  app/services/             # Domain logic:
                            #   datastore (parse/store/profile cache), profile, quality,
                            #   cleaning, pipeline, stats, export, sql_engine (DuckDB,
                            #   allowlist), formula_engine (spreadsheet), spreadsheet,
                            #   charts/advanced_charts, notebooks, reports, ml, ai,
                            #   execution_engine, causal_inference, quant_finance,
                            #   mlflow_integration
  app/workers/worker_runner.py   # Standalone worker: poll, claim, run, recovery, cleanup
  alembic/versions/         # Migrations: 001_initial (schema), 002_jobs_lifecycle (jobs columns)
worker/                     # Runtime directory (empty; worker process runs from backend/)
```

## Data flow

```
Upload (multipart) ─► validate_upload (extension/size/signature)
                  ─► parse_file (pandas) ─► canonical parquet (storage/canonical/)
                  ─► Dataset row + DatasetColumn rows + DatasetVersion rows (Postgres/SQLite)
Preview/profile  ─► load_canonical (parquet) ─► profile_dataframe / quality_issues (cached per version)
SQL workspace    ─► DuckDB in-memory, registered DataFrames ─► allowlist validation
                  (limit-capped rows, 100-col cap, 1 GB memory limit)
Analysis         ─► stats.py / econometrics / ml services (SciPy/NumPy/statsmodels/sklearn)
Jobs             ─► Job rows (Postgres/SQLite) ─► worker claims atomically (status QUEUED→RUNNING)
```

## Storage layout

- `storage/canonical/*.parquet` — versioned analytical data (the source of truth for analysis).
- `storage/incoming/*` — raw uploads during processing (deleted? no — retained for audit; see docs/DATABASE_SCHEMA).
- `cache/profile_<dataset_id>_v<version>.json` — cached profiles.
- `exports/*` — generated CSV/JSON/XLSX/HTML/PDF/Parquet exports.

## Frontend (`frontend/`)

React + Vite + Tailwind + Zustand + TanStack Query. Auth via HttpOnly cookie (`nexus_token`) + CSRF header (`X-CSRF-Token`) for state-changing calls. `api.ts` prefixes every path with `/api/v1`.

## Security layers (in order)

1. Transport/network (CORS allowlist, HTTPS in production).
2. Authentication: JWT cookie + CSRF double-submit; token revocation on logout.
3. Authorization: server-side, per-endpoint, per-tenant.
4. Input validation: Pydantic schemas + SQL allowlist + file-type checks.
5. Error handling: structured errors, no stack traces.
6. Observability: request IDs, JSON logs, health/readiness probes.

## Concurrency model

- API requests: async FastAPI handlers (I/O-bound); CPU-heavy analysis is run in the worker process.
- Worker: single process, polls every `--poll` seconds, claims up to `--max-jobs` per cycle.
- Database: SQLAlchemy pool (10 + 20 overflow for PostgreSQL, WAL for SQLite).
- Job claiming: atomic (SQLite `UPDATE...RETURNING` / PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED`).
