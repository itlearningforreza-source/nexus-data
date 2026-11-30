# Changelog

## Unreleased — Final Beta Hardening (limited public beta)

- **Formula engine:** resolved 3 remaining `test_formula_validation` failures; **all 95 formula + 38 regression tests pass**; **explicit contract**: `evaluate()` pure (returns `FormulaError`, never raises incl. parser errors) vs `set_formula()`/`set_cell('=...')` stateful; `_coords_to_a1`/`_a1_to_coords` verified matrix (`=A1+A2`@(2,0)→**A3**); `recalculate` rebuilds dependency graph from stored formulas, persists, topological order, `Sheet!A1` keys; `docs/FORMULA_ENGINE.md`; added `tests/test_formula_engine.py`.
- **Notebook security:** **`NOTEBOOK_EXECUTION_ENABLED` default false**; `/notebooks/run-cell`→`notebook_disabled`; `/notebooks/execution-status`; UI hides Run; length cap; tenant; documented **not a hard sandbox**; `execute_cell` returns disabled. 
- **Deployment topology:** **single worker** (`gunicorn --workers 1`); documented in-memory non-shared state; `docs/DEPLOYMENT_TOPOLOGY.md`. 
- **Backup/restore VERIFIED on real PostgreSQL 18.6** (isolated): `pg_dump`/`pg_restore`, parity, relationships, app-on-restored, corrupted/missing/truncated/interrupted rejection; **FIX `001_initial` `organization_users`→`users` ordering for PostgreSQL**; `docs/BACKUP_RESTORE_VERIFIED.md`. 
- **Data engine:** `time_series` date; ANOVA/Kruskal NaN; `detect_outliers`; `safe_arithmetic`; nullable `Int64`; XLSX **decompression-bomb**; CSV injection; `_match...`. 
- **ML:** no leakage. **Quant:** `max_weight`/`min_weight` bounds; `sector_constraints` rejected; synthetic-control `except`. 
- **Docs:** `docs/BETA.md`, `docs/FORMULA_ENGINE.md`, `docs/DEPLOYMENT_TOPOLOGY.md`, `docs/BACKUP_RESTORE_VERIFIED.md`; corrected `SECURITY.md` (PBKDF2 210k), `REMAINING_WORK`, honest; `RELEASE_READINESS`. 

## 2.0.0 — Remediation & Engineering Evolution

This is a major remediation release. Notable changes:

- **Security:**
  - Rotated all committed secrets (`supersecretkey`/`superjwtsecret` → strong random values); `.env` and `nexus.db` untracked; `__pycache__/*.pyc` untracked.
  - HttpOnly `nexus_token` cookie for browser sessions + CSRF double-submit (`nexus_csrf` cookie + `X-CSRF-Token` header).
  - Server-side JWT revocation on logout; token revocation on password change.
  - Rate limiting: non-blocking sliding window (Redis when available in production).
  - CORS allowlist enforced in production.
  - Tenant isolation fixed on datasets list/detail, projects list, SQL schema/queries/snippets/history, ML models — users now see only their own data.
  - Upload validation: path traversal, size limits, magic-byte checks; `SQLSafetyError` strengthened (renamed `write_functions_blocked` etc.).
  - `datetime.utcnow()` deprecated → `datetime.now(timezone.utc)` where possible.
- **Backend:**
  - Fixed duplicate `Job` models (`app.core.jobs.Job` ≠ `app.models.entities.Job`) — import error when both loaded.
  - `claim_next_job` atomic (SQLite `UPDATE...RETURNING`; PG `SELECT ... FOR UPDATE SKIP LOCKED`) — no more duplicate claims.
  - `retry_count` now increments on failure (was on claim). Exponential backoff; dead-letter via `list_failed_jobs` + `retry_failed_job`.
  - Job timeouts enforced (`enforce_job_timeouts`), recovery of abandoned jobs on worker start (`recover_abandoned_jobs`).
  - Fixed `worker_runner` broken `_dispatch_task` import; implemented real `report_generate`/`data_export` handlers.
  - API standardization: all routes under `/api/v1/...` (removed double-prefix in `misc.py`).
  - Fixed `NameError` (`Project`) in `list_datasets`; fixed `ImportError` in `main.on_startup`; fixed `os` import placement in `main.py`.
  - Fixed `Favorite` duplicate-index bug breaking `create_all` on fresh DBs.
  - Preview JSON-safe (`_jsonable`) — NaN values rejected by starlette fixed.
  - Error messages sanitized (`misc._ready` returns 503 without leaking internals).
- **Data engine / stats:**
  - `descriptive`: boolean columns cast to float (numpy 2 rejects bool arithmetic).
  - `ttest`: one-sample t-test unbound variable fixed; two-sample uses proper group semantics.
  - `mann_whitney`/`wilcoxon`: group semantics.
  - `_diff_ci`: Welch SE for independent groups.
  - `linear_regression`: singular design → `ValueError` (tested).
- **Frontend:**
  - Removed localStorage tokens; cookie-based auth + CSRF headers.
  - Fixed TypeScript errors introduced during remediation (unused imports, `Badge variant`→`tone`, `cellToString` import, `value ?? ''`); `npm run build` passes.
  - Fixed `getProjectForUser`-style issues: `pages/ML.tsx`, `MLPanel.tsx` call `/ml/models/...` (was `/api/ml/models/...`).
- **Tests:** 100+ new tests; full suite passes (`python -m pytest tests/ -q`).
- **Docs:** 15+ new documents (README, ARCHITECTURE, SECURITY, DATABASE_SCHEMA, API_DOCUMENTATION, DATA_ENGINE, STATISTICAL_METHODS, TESTING, ...).

## 1.0.0 (initial)

- NEXUS DATA platform implementation (FastAPI backend, React frontend, alembic migrations 001).
