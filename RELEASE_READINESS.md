# Release Readiness — Evidence-Based (Limited Public Beta)

Honest status; nothing claimed without evidence. See `docs/REMAINING_WORK.md`, `docs/BETA.md`,
`docs/AUDIT_INVENTORY.md`, `docs/FORMULA_ENGINE.md`, `docs/DEPLOYMENT_TOPOLOGY.md`.

## Build / Tests (verified on this machine, Python 3.14.8 local / image 3.11, Node 22)

| Check | Command | Result |
|---|---|---|
| Backend tests | `cd backend && python -m pytest tests/ -q` | **309 passed, 0 failed**, ~32s. (Baseline start: 229+42.) |
| Formula tests | `tests/test_formula_validation.py` + `tests/test_formula_engine.py` | **95 + 38 passed.** |
| Frontend build | `cd frontend && npm run build` | **pass** (`tsc`+`vite`, ~460 kB JS). |
| Frontend lint | `npm run lint` | eslint not installed in env; not enforced. CI documents. |
| Alembic | `python -m alembic upgrade head` clean **SQLite + PostgreSQL 18.6** | **pass.** (Fixed `001_initial` PostgreSQL ordering.) |
| App import / compile | `python -c "import main"` / `compileall` | **pass.** |
| Dependency audit | `python -m pip_audit -r requirements.txt` | **no known vulnerabilities.** |
| Container build+run | `docker build -f Dockerfile.prod` + `docker run` + `alembic upgrade head` + `gunicorn --workers 1` | **pass; `/health`+`/ready`.** frontend image **pass.** |

## Core workflow (verified end-to-end scratch DB + TestClient)

IMPORT→PROFILE→PREPARE→ANALYZE→VISUALIZE→EXPORT→REOPEN; register/login/logout/me/change-password;
projects; CSV upload; profile/quality; ttest; descriptive; linear regression; chart; export+download;
**cross-user 403/404**; `/health`,`/ready`. **No dead controls in critical paths.** 

## Security

- **Strict tenant isolation** server-side; no ownerless. **`tests/test_tenant_isolation.py`.**
- Auth PBKDF2-SHA256 210k + JWT + HttpOnly + CSRF + revocation + rate-limit + secure headers + safe errors + request IDs. **No frontend-only.**
- **No committed secrets**; `.gitignore`; prod `SECRET_KEY`/`JWT_SECRET`/`CSRF_SECRET` ≥32 + `COOKIE_SECURE` + `ENV=production`+`DEBUG=false` + `CORS` + no `*`; `scripts/rotate_secrets.sh`. **Rotated local `.env`.** **`.env` in nexus-data git history (commit `97f961d`) had `supersecretkey`/`superjwtsecret`/`nexus_password` → ROTATE; history not rewritten.** Parent `generate_nexus_data.py` (other repo) would recreate hardcoded secrets.
- **No `eval`/`exec`.** Formula AST; `safe_arithmetic`; read-only SQL + no file-IO + `enable_external_access=false` + limits. 
- Upload allowlist+size+empty+signature+**XLSX decompression-bomb**+safe name+uuid+no exec+parse cleanup. **CSV/Excel injection** + **HTML escape** + `iframe sandbox` + per-user exports + `Path.name` + no path traversal. 
- **Notebook execution DISABLED by default** (`NOTEBOOK_EXECUTION_ENABLED=false`); restricted subprocess **not a hard boundary**; no API bypass; UI hides; see `docs/SECURITY.md`. 
- `pip-audit` clean; base images pinned; non-root; no `latest`; **single-worker**; no secret scan committed beyond CI doc. 

## Data integrity

Canonical Parquet; non-mutation; versions+restore; null handling (zero≠missing); nullable `Int64`; dup-col de-dup; `parse_nulls`; snapshots. **`time_series` date; ANOVA/Kruskal NaN; `detect_outliers`; `safe_arithmetic`; no `**`→`^`.**

## Analytical correctness

`tests/test_stats_validation`(29) vs **SciPy/NumPy**; `test_stats`; `test_econometrics`; `test_ml*`(27) vs **scikit-learn**; manual `f_oneway`; OLS `lstsq`+`inv` SE + `scipy.t`; `ROUND` half-away; `STDEV`; formula regression; **no leakage**; no fabricated. **Caveat:** spreadsheet subset; `VLOOKUP` subset; `XLOOKUP` no; `quant sector` rejected; `max_weight`/`min_weight` bounds; not claiming causation/significance=practical. See `docs/SPREADSHEET_LIMITS.md`, `docs/REMAINING_WORK.md`.

## Jobs

`QUEUED→RUNNING→COMPLETED`, `FAILED`,`CANCELLED`,**`TIMED_OUT`**; atomic claim; idempotency; retry+backoff; timeout; cancel; recovery; dead-letter; ownership; **`dispatch_job` non-ambiguous**; result persisted before COMPLETED. 

## Backup & restore — VERIFIED

**`docs/BACKUP_RESTORE_VERIFIED.md`**: real **isolated PostgreSQL 18.6**; `alembic upgrade head`; realistic data; `pg_dump`/`pg_restore`; parity; relationships; **app-on-restored**; corrupted/missing/truncated/interrupted rejection; no prod touched. `docs/BACKUP_RESTORE.md` + `backend/scripts/verify_backup_restore.sh`. 

## Deployment — VERIFIED

Clean `docker build` backend+frontend; prod `gunicorn --workers 1` + `alembic upgrade head`; `ENV=production DEBUG=false`; secrets; `CORS`; `COOKIE_SECURE`; non-root; `curl`+`gunicorn`; healthchecks; restart; volumes; `/health`+`/ready`. `docs/DEPLOYMENT_TOPOLOGY.md` **single-worker**. **HTTPS reverse-proxy recommended (not provided cert).** **CI** `.github/workflows/ci.yml`. 

## Known limitations (disclosed; `docs/BETA.md`, `docs/REMAINING_WORK.md`)

Single worker; in-memory revocation/workbook/rate-limit; **no password reset / account deletion / refresh token**; no RBAC/sharing; **notebook disabled**; econometrics/quant service-only; spreadsheet subset; no full WCAG; backend deps unpinned (`pip-audit` clean); no SLA/certification; no 10M benchmark; profile 1M ~20s. 

## Release gates

1 Build ✅ · 2 Tests ✅ (309/309) · 3 Security ✅ · 4 Data integrity ✅ (backup verified) · 5 Core ✅ · 6 UX ✅ · 7 Deployment ✅ · 8 Docs ✅ · 9 Product integrity ✅ · notebook restricted/disabled ✅ · single-worker documented ✅ · no fake functionality ✅.

## Release recommendation

**READY FOR LIMITED PUBLIC BETA** (not full public release). See `docs/BETA.md`.
