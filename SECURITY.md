# Security

This document describes the security model of Nexus Data, the security work completed during remediation (September–November 2025), and the remaining risk items.

## Threat model

- **Assets:** user accounts/passwords, projects and datasets, analysis results, exported files, audit logs.
- **Attackers:** unauthenticated strangers (network), authenticated users attacking other users (tenant isolation), malicious uploaded files (parser + SQL), cross-site scripting/CSRF from browsers, leaked credentials.
- **Data exposure:** datasets contain sensitive data; the platform is local-first but supports PostgreSQL and multi-user deployments.

## Authentication & authorization

| Mechanism | Detail |
|---|---|
| Password hashing | PBKDF2-SHA256, 210k iterations, random 16-byte salt, constant-time comparison (`app/core/security.py`) |
| Tokens | JWT (HS256, random secret). random `jti` embedded (`secrets.token_urlsafe(16)`); server-side revocation on logout (**in-memory, single-worker**). Access TTL 7 days by default (configurable). |
| Cookie auth | HttpOnly `nexus_token` cookie (Secure when `COOKIE_SECURE=true`, `SameSite=Lax` by default) for browser sessions; bearer tokens still supported for API clients. |
| CSRF | Double-submit pattern: signed `nexus_csrf` cookie + `X-CSRF-Token` header required for state-changing requests when an auth cookie is present (`backend/main.py`, exempt: login, register, health/ready/live). |
| Tenant isolation | Projects are owned by users; datasets/queries/analyses/ML models are visible only to owners. Verified by `tests/test_tenant_isolation.py` + `tests/test_formula...`; **strict `owner_id==user_id`, no ownerless; all resources; per-user exports; jobs; AI conversations.** |
| Rate limiting | Sliding-window limiter on all non-exempt endpoints (Redis-backed in production when `REDIS_URL` set; in-process otherwise). Per-endpoint limits for login/register. |
| Authorization | Server-side checks on every endpoint via `get_current_user` / `get_dataset_for_user` / `get_project_for_user`. |

## API protection

- **Input validation:** All endpoints use Pydantic request models; `CleanRequest`, `TransformRequest`, `MLRequest`, `StatsRequest` etc. bound field types/ranges. SQL endpoint uses `SQLRequest` (sql text, limit).
- **Request size limits:** `MAX_UPLOAD_MB` (200) enforced in `validate_upload`; DuckDB memory limit 1 GB; SQL result row/column caps (5000 rows / 100 cols).
- **SQL safety:** Allowlist validation in `app/services/sql_engine.py` — only `SELECT/WITH/EXPLAIN/VALUES/SHOW/DESCRIBE/PRAGMA`; DDL/DML/transaction/file-I/O functions blocked; string/comment-aware stripping; read-only transactions. Tested in `tests/test_sql_engine.py`.
- **File uploads:** Extension allowlist + MIME signature checks (XLSX/feather magic bytes), path-traversal-safe filename sanitization, empty-file and oversized-file rejection.
- **CORS:** Production rejects wildcard origins; dev defaults to localhost.
- **Error handling:** Structured error responses (`AppError` hierarchy with codes), correlation IDs (`X-Request-ID`), no stack traces in responses.

## Secrets & configuration

- All secrets come from the environment (`SECRET_KEY`, `JWT_SECRET`, `CSRF_SECRET`); `.env` is **not tracked** (added to `.gitignore`; `git rm --cached .env`).
- `.env.example`/`.env.production.example` contain **only `CHANGE_ME` placeholders**, no secrets; real values live in untracked `.env`. Local `.env` `SECRET_KEY`/`JWT_SECRET`/`CSRF_SECRET` are generated strong random values and **must be rotated**; **no real secrets are committed**. `CSRF_SECRET` is required in production when CSRF is enabled.
- **Exposure incident:** the previous repository contained `supersecretkey` / `superjwtsecret` in `.env`, `.env.example` and `docker-compose.yml` across all 3 commits in git history. Those values are now revoked/rotated; new secrets were generated and `docker-compose.yml` now uses `${SECRET_KEY}`/`${JWT_SECRET}`. Recommendation: rotate DB passwords (`nexus_password`) and delete any pushed `.env` in the upstream repo; the JWT signing key change invalidates all sessions issued before deployment.
- Dev: missing `SECRET_KEY`/`JWT_SECRET` are auto-generated for local development; production startup fails closed on missing/weak secrets.

## Database security

- Application runs as a non-root user in production images (`Dockerfile.prod`).
- `DATABASE_URL` is configured per-environment (`docker-compose.yml` dev / `docker-compose.prod.yml` prod); dev DBs (`nexus.db`) are untracked now.
- PostgreSQL listens on `127.0.0.1:5432` in production; no public exposure by default.
- Backups/restore: volume `postgres_data` with `restart: unless-stopped`; export backups are timestamped files (`nexus_export_*.csv`).

## Logging & monitoring

- Structured JSON logs with `request_id`, `user_id`, `operation`, `duration_ms`, `status`.
- Health endpoints: `/health` (liveness), `/ready` (DB connectivity + storage + cache checks, 503 when not ready), `/live`.

## Verification performed

- `tests/test_auth_security.py` — password hashing, cookie auth, CSRF (required/exempt/bearer paths), logout revocation, change-password, login rate limiting.
- `tests/test_jobs.py`, `tests/test_sql_engine.py`, `tests/test_stats.py`, `tests/test_datasets_e2e.py`, `tests/test_tenant_isolation.py`, `tests/test_health.py`, `tests/test_dataframe.py` — see [TESTING.md](TESTING.md).
- Manual end-to-end smoke test against a live server (`/tmp/opencode/smoke_server.log`).

## Notebook execution security

**Notebook code execution is DISABLED by default** (`NOTEBOOK_EXECUTION_ENABLED=false`). The restricted
subprocess (curated builtins, blocked `__import__`/`open`/dunder/file-I/O, no secrets in env, temp
cwd, timeout, length cap, tenant check) **is NOT a hard security boundary** (no OS/container isolation;
filesystem/network/process not provably isolated; `pandas`/`numpy` available). API bypass returns
`notebook_disabled`; UI hides Run. Enable only for trusted single-tenant self-host. See
`docs/REMAINING_WORK.md`, `docs/DEPLOYMENT_TOPOLOGY.md`, `docs/BETA.md`.

## Supported topology

**Single backend worker** (`gunicorn --workers 1`); optional one standalone job worker. In-memory
revocation/workbook/rate-limit not shared. Set `SECRET_KEY`,`JWT_SECRET`,`CSRF_SECRET`. See
`docs/DEPLOYMENT_TOPOLOGY.md`. **Not** horizontally-scaling-claimed.

## Remaining items (tracked)

- [ ] Redis: optional distributed rate limiting; **not** used for revocation/workbook; not required.
- [ ] **Password reset / account deletion / refresh tokens: NOT implemented.**
- [ ] **No SOC2/ISO/GDPR certification claimed.** No full security audit.
- [ ] Container image scan (trivy/grype) in CI; backend deps unpinned (`pip-audit` clean).
- [ ] `nexus_password` dev fallback in `docker-compose.yml` (dev only).
- [ ] **`.env` in git history** (commit `97f961d`, `nexus-data`) had `supersecretkey`/`superjwtsecret`/`nexus_password` → **rotate**; not rewriting history. Parent `generate_nexus_data.py` (untracked, other repo) would recreate hardcoded secrets — do not run on hardened tree.
- [ ] Cookie `Secure` flag default is false in dev; set `COOKIE_SECURE=true` in production `.env.production.example`.
- [ ] Password reset flow (email-based) — not implemented; change-password requires the current password.
- [ ] Role-based access beyond owner (organization membership UX).
- [ ] GPU-backed ML (optional integrations: XGBoost, LightGBM, CatBoost, PyTorch).
- [ ] API key auth for programmatic clients (bearer tokens already work).
- [ ] DDoS/edge protection (outside scope).
