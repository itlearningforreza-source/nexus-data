# Release Readiness — Evidence-Based

Honest status. Nothing below is claimed without evidence. See `docs/REMAINING_WORK.md` for limits.

## Build / Tests (verified on this machine, Python 3.14.8, Node 22)

| Check | Command | Result |
|---|---|---|
| Backend tests | `cd backend && python -m pytest tests/ -q` | **268 passed, 3 failed**, ~40s. 3 known failures in `tests/test_formula_validation.py::TestFormulaDependencyTracking` (cell-key `Sheet1!C3` vs `_coords_to_a1(2,0)='A3'` — test uses `evaluate(...,2,0)` which is cell A3 but asserts `C3`; underlying feature works, see note). |
| Frontend build | `cd frontend && npm run build` | **pass** (`tsc` + `vite build`, ~460 kB JS). |
| Frontend lint | `npm run lint` | not enforced in CI yet. |
| Alembic | `python -m alembic upgrade head` (clean DB) | **pass** (001→002). |
| App import | `python -c "import main"` | **pass**. |
| Dependency audit | `python -m pip_audit -r requirements.txt` | **no known vulnerabilities**. |
| Container build | `docker build -f Dockerfile.prod backend` | see verification log; base `python:3.11-slim-bookworm`, non-root, `gunicorn`, `curl`, healthcheck. |

## Core workflow (verified end-to-end, scratch DB)

IMPORT→PROFILE→PREPARE→ANALYZE→VISUALIZE→EXPORT→REOPEN + tenant isolation + health:

- register (200), login, logout, `/auth/me`, `change-password`.
- create project, **upload CSV** (200, 6×4), **profile** (null_pct 4.17, quality 98.1),
  **t-test** (p=0.5997), **descriptive** (mean 84.667), **linear regression**, **chart build**,
  **export CSV** + **download**, reopen/list, **cross-user 403/404**, `GET /health`,`GET /ready`.

## Security (implemented + tested where noted)

- Strict **tenant isolation** server-side (`owner_id` match; no ownerless access) across
  projects/datasets/charts/dashboards/notebooks/reports/analyses/ML/search/exports/jobs/AI conversations. (`tests/test_tenant_isolation.py`, scratch E2E.)
- Auth: PBKDF2-SHA256 password hashing; JWT; HttpOnly cookie; CSRF double-submit; token revocation
  on logout (in-memory); rate limiting; secure headers/CSP; request IDs; safe errors. **No frontend-only auth.**
- Secrets: no committed `.env`; `.gitignore`; production validation requires ≥32-char `SECRET_KEY`/`JWT_SECRET`/`CSRF_SECRET`; `COOKIE_SECURE`; `ENV=production`+`DEBUG=false`; `scripts/rotate_secrets.sh`. **Local dev `.env` secrets were rotated.** Weak dev-compose DB password replaced with `${POSTGRES_PASSWORD}`; `CORS_ORIGINS=*` removed; prod uses `${...}`. **Caveat:** `.env` in git *history* (commit `97f961d`) had `supersecretkey`/`superjwtsecret`/`nexus_password`; anyone who cloned that commit must **rotate**. Current secrets are not in git.
- Uploads: extension allowlist, size limit (`MAX_UPLOAD_MB`), empty reject, XLSX zip-signature + Feather signature, safe filename, `uuid` storage, parse-then-cleanup, no code execution. (`tests/test_dataframe.py`, `test_security_fuzz.py`.)
- CSV/Excel **formula injection** neutralized on export (`'`-prefix for `= + - @ \t \r`). HTML output escaped. Report HTML escaped; **iframe `sandbox=""`.** XSS review.
- SQL: read-only `validate_sql` allowlist+denylist, string/comment stripping, no file-I/O funcs, `enable_external_access=false`, `memory_limit`, `threads`, `MAX_ROWS`, `MAX_COLS`, safe error; applied to SQL endpoint + execution engine. No raw `eval`. **`pipeline.calculate` uses a safe `ast` arithmetic evaluator; no `df.eval`.**
- Notebook: restricted subprocess sandbox; **not a hard security boundary** (see `docs/REMAINING_WORK.md`); no secrets in env; blocked `__import__`/`open`/dunder/file-I/O; timeout. 
- CORS allowlist; production no `*`; `allow_credentials`. Path traversal blocked (`Path(name).name`, `_safe_filename`, uuid storage, per-user export dir). SSRF: no user-controlled outbound URLs except optional `AI_BASE_URL` (operator-set).
- **Not implemented:** password reset (no email infra), refresh tokens, account deletion, distributed revoked-token store, hardened container sandbox for notebooks.

## Data integrity

- Canonical Parquet; input never mutated (operations return copies / new version); `_commit_version` snapshots; `restore`; strict null handling (zero ≠ missing); `Int64` nullable ints; duplicate-column de-dup; `parse_nulls`. 
- **Stats correctness** validated against SciPy/NumPy reference (`tests/test_stats_validation.py`, `test_stats.py`, `test_econometrics.py`, `test_ml_validation.py`). Manual scratch: ANOVA-with-NaN matches `scipy.f_oneway`. **`time_series` `date` bug fixed.** **ANOVA/Kruskal NaN-alignment fixed.** 
- **ML:** no data leakage (split before encoder/preprocessor fit; `LabelEncoder` on train; preprocessing in Pipeline on train; `random_state`). 
- **Formula engine** rewritten: AST, no `eval`, error propagation, circular detection, named ranges, dependency graph, `recalculate`, safe. `ROUND` half-away. **3 known test gaps** (see Tests).

## Jobs

- States `QUEUED→RUNNING→COMPLETED`, `FAILED`, `CANCELLED`, **`TIMED_OUT`**; atomic claim (`UPDATE...RETURNING` / `FOR UPDATE SKIP LOCKED`); idempotency key; retry+exponential backoff; timeout; cancellation; recovery; dead-letter; progress; ownership; **`dispatch_job` not ambiguous** (`WORKER_INLINE` xor standalone worker); completed only after result persisted. 

## Known gaps (not launch-blocking if disclosed; see docs/REMAINING_WORK.md)

3 formula test assertions (cell-key naming), in-memory workbook/revocation, no password reset/refresh/account-deletion, no RBAC sharing, no committed CI workflow, econometrics/quant not HTTP-exposed, notebook sandbox not hard boundary, `VLOOKUP` subset, profile 1M ~20s.

## Release recommendation

**READY FOR LIMITED PUBLIC BETA** — core import→profile→prepare→analyze→visualize→export→reproduce
works and is verified; stats validated; tenant isolation enforced; security hardened; honest docs;
**not** "READY FOR PUBLIC RELEASE" because: 3 known test failures, no committed CI, no email-based
password reset, no account deletion, notebook sandbox not a hard boundary, no multi-worker shared
state, backup-restore verified procedure provided but not automated, no full WCAG audit, unpinned
backend dependency versions (pip-audit clean now). Core, honestly-disclosed limitations.
