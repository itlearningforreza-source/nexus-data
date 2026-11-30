# Remaining Work / Known Limitations (honest)

See the machine-verified test suite for what is checked. Nothing below is claimed as complete.

## Core

- **Notebook execution is DISABLED by default** (`NOTEBOOK_EXECUTION_ENABLED=false`). The restricted subprocess is **not** a hard security boundary (curated builtins + blocked `__import__`/`open`/dunder/file-I/O + no secrets env + temp cwd + timeout is not OS-level isolation; filesystem/network/process not provably isolated; `pd`/`np` still available). Enable only for trusted single-tenant self-host. API returns `notebook_disabled`; UI hides Run. For untrusted multi-tenant use, run in an isolated container/namespace. See `docs/SECURITY.md`.
- **In-process state:** spreadsheet workbooks (`_workbooks`) and revoked-token set are in-memory per process; not persisted/shared. Logout invalidation is per-process. **Single-worker topology required** (`gunicorn --workers 1`); multi-worker NOT claimed. See `docs/DEPLOYMENT_TOPOLOGY.md`.
- **Password reset:** NOT IMPLEMENTED (no email infrastructure in this repo). `change-password` (with current password) is implemented. Account deletion: NOT IMPLEMENTED.
- **Refresh tokens:** NOT IMPLEMENTED. Single 7-day access token (configurable `ACCESS_TOKEN_EXPIRE_MINUTES`) + revocation on logout (in-memory). 
- **Organization/team RBAC:** models exist (`Organization`, `OrganizationUser`, roles) but server-side permission checks currently rely on per-resource `owner_id`; no multi-user sharing UI. Tenant isolation enforced server-side.
- **CSRF:** double-submit cookie implemented; bearer-token API clients exempt. `CSRF_SECRET` required in production.

## Econometrics / ML / Quant

- **Econometrics & causal inference** and **quantitative finance** are implemented as backend services with unit tests, but are **not exposed via public HTTP endpoints** and not part of the guaranteed core workflow. Verify per-model assumptions; no causal claims from observational data; no look-ahead/survivorship guarantees. `linearmodels` optional.
- **ML:** `run_ml` prevents target/feature leakage (split before encoder/preprocessor fit); preprocessing fitted on train only. Not a guarantee against leakage in user-provided engineered features. Model persistence (`MLModel.path`) is recorded as `"auto"`; trained artifacts are not reloaded for prediction. No `/ml/predict` endpoint.
- **MLflow** optional experiment tracking; lazy; not required.
- **AI Analyst:** rule-based intent + computed facts; optional external LLM enhancement (`AI_API_KEY`/`AI_BASE_URL`) receives ONLY computed facts (no raw rows); no prompt-injection guarantees; `llm_enhanced` flag; graceful fallback. **Not claimed to inspect data when disabled.** No cost monitoring.
- **Spreadsheet parity:** see `docs/SPREADSHEET_LIMITS.md`.

## Platform

- **CI** `.github/workflows/ci.yml` + `docs/CI.md` (backend test, migration, pip-audit, secret scan, frontend `npm ci`+build, container builds). Not executed in this sandbox.
- **No hardened container image scan** performed here; base images pinned; non-root Dockerfiles. Run `trivy`/`grype` in CI.
- **Performance benchmarks** in this report are measured on the local machine where stated; **not fabricated**; 10M-row test not run on this hardware.
- **Accessibility** reviewed for contrast/keyboard basics; full WCAG audit not completed.
- **Backup/restore** procedure documented + **VERIFIED on real PostgreSQL 18.6** (`docs/BACKUP_RESTORE_VERIFIED.md`); not automated in-app. `001_initial` PostgreSQL ordering fixed.
