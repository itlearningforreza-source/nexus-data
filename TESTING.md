# Testing

Test strategy: **unit → integration → API → E2E → reference validation**.

## Commands

```bash
cd backend
python -m pytest tests/ -q                    # full suite (~100 tests, ~20–25s)
python -m pytest tests/ -q --durations=10     # slowest tests
python -m pytest tests/test_stats.py -q        # single module
python -m pytest tests/test_jobs.py -q -k cancel  # single test
```

## Test layout (`backend/tests/`)

| File | Scope |
|---|---|
| `conftest.py` | Test env bootstrap (env vars before app import, temp DB/dirs, unique emails, autouse jobs cleanup) |
| `test_health.py` | `/health`, `/ready`, `/live` (incl. DB check, 503 path semantics) |
| `test_auth_security.py` | PBKDF2 roundtrip, JWT revoke, cookie auth flow, CSRF required/exempt/bearer paths, logout revocation, change-password, login rate limit |
| `test_jobs.py` | Job lifecycle: atomic claim, priority order, retries + backoff, max retries → FAILED, cancel queued/running, timeouts, recovery of abandoned jobs, idempotency, dead-letter retry |
| `test_sql_engine.py` | Allowlist (SELECT/WITH/EXPLAIN allowed; INSERT/UPDATE/DELETE/DDL/ATTACH/LOAD blocked), injection resistance, row caps, error contracts |
| `test_stats.py` | **Reference tests** vs SciPy/NumPy: descriptive, t-tests, ANOVA, chi-square, Mann-Whitney, Wilcoxon, correlation, OLS on known coefficients |
| `test_datasets_e2e.py` | End-to-end HTTP flow: register → project → import-demo → preview → profile → stats → SQL → export → clean → transform → versions → restore → duplicate → delete |
| `test_dataframe.py` | `validate_upload`, `parse_file`, `parse_nulls` edge cases (path traversal, empty files, bad CSVs) |
| `test_tenant_isolation.py` | Cross-user data visibility (datasets list, detail, upload, SQL schema) |

## Rules

- Never use mocks for production-critical behavior; DBs are real (throwaway SQLite).
- Numerical tests use tolerances (`pytest.approx(..., rel=1e-9)`) appropriate to the algorithm, except exact-value reference checks.
- No test deletes user data (`backend/nexus.db`) — tests use temp DBs.
- All tests must pass before merge: `python -m pytest tests/ -q`.

## Coverage of the mission's checks (Definition of Done)

- Features exist in source (verified: routes in `app/api/endpoints/*`, services in `app/services/*`).
- Input validation: Pydantic schemas + `validate_sql` + `validate_upload` (tested).
- Error handling: structured errors (`app/core/errors.py`) tested via API tests.
- Authorization: tested via `test_tenant_isolation.py`.
- Automated tests: `tests/` suite, run above.
- Performance: see `docs/REMAINING_WORK.md` (benchmarks measured).

## End-to-end user flows (manual checklist)

1. Register/login → 2. Create project → 3. Upload dataset → 4. Inspect schema → 5. Clean → 6. Transform → 7. Run stats/SQL → 8. Generate chart → 9. Export → 10. Reopen project → verify data/results consistent.

## CI

- `python -m pytest tests/ -q` (backend) and `npm run build` + `npm test` (frontend; see `frontend/package.json` — tests not yet implemented, build is).
