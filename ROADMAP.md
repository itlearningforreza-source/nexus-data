# Roadmap

Priorities are derived from the mission (students/researchers first, reliable basics before new features) and the audit findings.

## Current state (as of Nov 20, 2026)

- ✅ Core workflows: import → profile → clean → transform → analyze → export → reproduce (verified by `tests/test_datasets_e2e.py` + smoke test).
- ✅ Security remediation: secrets rotation, cookie auth, CSRF, revocation, tenant isolation, SQL allowlist, rate limiting (verified).
- ✅ Backend: job lifecycle (atomic claim, retries, timeouts, recovery), worker rework, startup recovery.
- ✅ DB: Alembic migrations 001–002, connection pooling, SQLite WAL pragmas, indexes.
- ✅ Testing: 100+ tests across health, auth, jobs, SQL engine, stats (reference-validated), datasets e2e, tenant isolation, dataframe units.
- ⚠️ Advanced modules implemented but test-coverage limited: econometrics, causal inference, quant finance, ML, AI analyst, notebooks, spreadsheets.

## Short-term (next 3–6 months)

- [ ] **P0 — Remaining security items** (see [SECURITY.md](SECURITY.md)): password reset flow, org/team RBAC UX, GPU-backed ML (optional).
- [ ] **P0 — AI Data Analyst polish**: cost monitoring, provider abstraction verification, prompt injection resistance tests, sensitive-data redaction in prompts.
- [ ] **P1 — Causal inference hardening**: econometrics validation suite (DiD with staggered adoption, RDD validation), threats-to-validity documentation per module.
- [ ] **P1 — ML evaluation hardening**: confusion matrix, precision/recall, ROC-AUC, PR-AUC, learning curves exports (already in module — test coverage).
- [ ] **P2 — Spreadsheet parity**: implement listed high-value formulas (SUMIFS, XLOOKUP, FILTER, SORT, UNIQUE, SEQUENCE, DATE functions); validate against LibreOffice/Excel references where feasible.
- [ ] **P2 — Econometrics docs + validation tests**: add reference checks for OLS on synthetic data.

## Long-term (6–12+ months)

- [ ] Distributed execution: Redis-backed queues, multi-worker scaling.
- [ ] Team workspaces, per-project RBAC, shared libraries (pipelines, notebooks as packages).
- [ ] Streaming ETL: large-file incremental processing (DuckDB external files, partial profiles).
- [ ] Integration marketplace: connectors (DBs, APIs, cloud storage).
- [ ] ML model registry with versioning and A/B evaluation.
- [ ] Self-serve data catalog: auto-generated schema docs, usage analytics.

## Not planned (avoid scope creep)

- Full Excel compatibility (behavioral differences documented in `docs/SPREADSHEET_LIMITS.md` when written).
- Real-time collaboration.
- Public SaaS deployment (local-first focus).

## Maintenance

- Quarterly security audits; rotate `COOKIE_SECRET`/`CSRF_SECRET` per policy.
- Quarterly test suite refresh; dependency updates (Dependabot-style cadence).
