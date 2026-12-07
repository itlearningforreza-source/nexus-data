# Nexus Data

**A local-first data workspace for importing, understanding, preparing, analyzing, visualizing, and reporting on data.**

Nexus Data is built for students, researchers, economists, analysts, and independent professionals. It does not require a cloud account and includes no telemetry. Data stays on your machine or your chosen deployment unless you explicitly configure an external AI provider.

> **Project status:** limited public beta. The verified core workflow is **import → profile → clean → transform → analyze → visualize → export → reproduce**. Advanced modules have narrower test coverage. See [Release readiness](RELEASE_READINESS.md), [remaining work](docs/REMAINING_WORK.md), and [known limitations](#known-limitations).

## Contents

- [Features](#features)
- [Quick start](#quick-start)
- [Docker](#docker)
- [Project structure](#project-structure)
- [Configuration](#configuration)
- [Database and migrations](#database-and-migrations)
- [API overview](#api-overview)
- [Workers and jobs](#workers-and-jobs)
- [Testing and quality checks](#testing-and-quality-checks)
- [Production deployment](#production-deployment)
- [Backup and restore](#backup-and-restore)
- [Security and privacy](#security-and-privacy)
- [Known limitations](#known-limitations)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [Documentation](#documentation)
- [License](#license)

## Features

### Data import and profiling

- Upload CSV, TSV, TXT, XLSX, XLS, JSON, JSONL, Parquet, and Feather files.
- Validate extension, size, empty content, selected signatures, and parseability; `MAX_UPLOAD_MB` defaults to 200.
- Canonicalize datasets to Parquet; preserve source filenames and original data without mutating the uploaded dataset.
- Preview rows; inspect column names, inferred types, nulls, cardinality, samples, distributions, quartiles, outliers, top values, and data-quality issues.
- Compute per-column numeric statistics and dataset-level completeness, uniqueness, consistency, validity, and quality scores.
- Version datasets; clean and transform create new snapshots; restore an earlier version; preserve history.
- Store per-dataset transformations and reproducible pipeline recipes.
- Provide demo datasets and project duplication.

### Cleaning and transformation

Cleaning operations include:

- duplicate removal; missing-value drop/fill; forward/backward fill; interpolation; replace; regex replace;
- trim, case normalization, title case; date parsing; type conversion; category normalization;
- outlier detection, removal, Winsorize, clipping; column removal.

Pipeline operations implemented by `apply_step()` include:

- `source`, `select`, `filter`, `rename`, `calculate`, `aggregate`;
- `join`, `union`, `pivot`, `unpivot`, `sort`, `group`, `sample`;
- `normalize`, `encode`, `dropna`, `fillna`, `slice`, `output`.

Restricted arithmetic `calculate` supports numeric columns, numeric constants, parentheses, `+`, `-`, `*`, `/`, `%`, `**`, and unary `+`/`-`; it does not permit `eval`, `exec`, function calls, attribute access, or arbitrary code.

> Some pipeline operations have documented integration limits. In particular, public join/union requires verifying right-dataset injection; see [remaining work](docs/REMAINING_WORK.md).

### SQL workspace

- DuckDB-backed analytical SQL.
- Read-only `SELECT`, `WITH`, `EXPLAIN`, `VALUES`, `SHOW`, `DESCRIBE`, `PRAGMA`.
- Block prohibited DDL, DML, transaction, file-I/O, write, attach/install/load, and other unsafe statements.
- Disable external access; register only datasets explicitly selected by the owner.
- Schema browser; saved queries; query history; snippets; result previews; CSV/TSV/JSON/XLSX/Parquet/HTML exports.
- Result safeguards: server `MAX_ROWS`, `MAX_COLS`, query output limits, and safe error mapping are implemented; operators must not treat read-only SQL as automatically resource-safe. Query timeout and stricter output clamping remain hardening items.

### Visualization and reports

Core chart outputs include bar, column, line, area, pie/donut, scatter, bubble, histogram, box, heatmap, KPI, table, funnel, radar, gauge, stacked, waterfall, sunburst, and related chart types where supported by `app/services/charts.py`.

- Chart recommendations; chart type/schema inspection; aggregation; grouping; sorting; chart persistence.
- Dashboards and dashboard elements; project dashboards.
- Report sections: title, paragraph/text, KPI, chart, table, AI insight; templates; preview; HTML and PDF export; report versioning.
- Dataset/table CSV, TSV, JSON, XLSX, Parquet, HTML exports; report HTML/PDF; formula-safe cell sanitization where supported.
- Advanced chart services exist, including ROC/PR, candlestick, statistical, and diagnostic charts, but are **not all exposed through public HTTP routes**.

### Statistics

- Descriptive statistics; missing counts; mode/quartiles/percentiles; range; variance; standard deviation; skewness; kurtosis.
- One-sample, independent, and paired t-tests; Welch independent testing; confidence intervals; effect sizes; normality notes.
- One-way ANOVA; eta-squared; chi-square; Cramér's V; Mann-Whitney U; Wilcoxon; Kruskal-Wallis.
- Pearson, Spearman, Kendall correlation; correlation matrix; pairwise p-values; correlation strength; explicit correlation-is-not-causation notes.
- OLS/multiple linear regression; coefficients; standard errors; t-statistics; p-values; R²; adjusted R²; RMSE; MAE; MSE; residual diagnostics where supported; equation output; rank/singular checks.
- Time series; date parsing; resampling; moving averages; trend; percent change/growth; duplicate timestamp handling; CAGR; result truncation.
- Non-finite values, small samples, constant data, collinearity, and missing values should be checked explicitly; valid output is not guaranteed for every ill-conditioned dataset.

Core numerical tests compare key results with **SciPy, NumPy, scikit-learn**, or known references. See `backend/tests/test_stats*.py`, `test_ml*.py`, `test_econometrics.py`, and [statistical methods](STATISTICAL_METHODS.md).

### Spreadsheet formula engine

A separate in-process workbook engine provides AST-based formula evaluation, not arbitrary code execution. Supported syntax includes:

- `A1`, `$A$1`, `$A1`, `A$1`, `A1:B2`, `Sheet!A1`, `'Sheet Name'!A1`, `A:A`, `1:1`;
- `+`, `-`, `*`, `/`, `^`, `&`, comparisons, unary `+`/`-`, postfix `%`, array literals;
- `IF`, `IFERROR`, `IFNA`, `AND`, `OR`, `NOT`, lookup (`VLOOKUP`, `HLOOKUP`, `MATCH`, `INDEX`), aggregation, math, text, date, statistics, regression, and correlation functions exposed in `FormulaRegistry`;
- dependency graph, dependents/dependencies, topological recalculation, named ranges, `FormulaError`, circular-reference checks.

See [formula engine contract](docs/FORMULA_ENGINE.md) and [spreadsheet limits](docs/SPREADSHEET_LIMITS.md). **Not full Excel/LibreOffice.** Some `XLOOKUP`, `SUMIFS`, `FILTER`, `SORT`, `UNIQUE`, `LET`, `LAMBDA`, array-spill, persistence, and frontend recalculation gaps remain. Known recalculation/tenant issues are tracked rather than claimed solved.

### Machine learning

Scikit-learn ML for **regression** and **classification**, plus clustering and anomaly analysis through the ML service. Features include:

- automatic task/feature inference; explicit feature selection; train/test split; numeric + categorical preprocessing; missing-value imputation; scaling; one-hot encoding; unknown-category handling;
- prevent target/feature leakage; fit preprocessing on training data only; random-state reproducibility; validation filtering; sensitive-data separation where supported;
- algorithms including linear regression, ridge, lasso, ElasticNet, random forest, gradient boosting, histogram gradient boosting, KNN, SVM; logistic regression; KMeans; DBSCAN; isolation forest; regression/classification variants listed in `app/services/ml.py`;
- evaluation metrics: MAE, MSE, RMSE, R², MAPE, accuracy, precision, recall, F1, ROC-AUC where applicable; confusion matrix where supported; feature importance; permutation importance where supported; model comparison; clustering silhouette; anomaly summaries; duration;
- `POST /api/v1/ml/train`; `GET /api/v1/ml/models`; `GET /api/v1/ml/tasks`; `POST /api/v1/ml/persist`; `POST /api/v1/ml/predict`;
- `/ml/persist` + `/ml/predict` currently target regression/classification artifacts; `/ml/persist` does not cover clustering/anomaly;
- optional MLflow integration; optional XGBoost/LightGBM/CatBoost/GPU are not required.

**Model registry versioning, automated retraining, A/B evaluation, and full model lifecycle are not implemented.** Persisted artifacts use trusted internal joblib serialization; never load attacker-controlled artifacts.

### Advanced analytics

Backend services + tests exist for selected **econometrics**, **causal inference**, and **quantitative finance**, including:

- econometrics: WLS, GLS, robust/HAC standard errors, 2SLS, fixed/random effects, DiD, RDD, PSM, synthetic control, ARIMA/VAR, GARCH where available;
- causal methods: propensity matching, synthetic control, regression discontinuity, difference-in-differences, causal evaluation; assumptions must be checked;
- quantitative finance: OHLCV, returns, Sharpe, Sortino, alpha/beta, CAPM, Monte Carlo, Black-Scholes, GARCH, portfolio optimization, risk metrics; constraints are limited;
- **not exposed as part of the guaranteed public HTTP core**; check current router registration before relying on them; statistical significance does not imply practical significance or causation.

### AI Data Analyst

- Chat with an owned dataset; conversations/messages; conversation list/rename; chart artifacts.
- Rule-based intent detection and real computed findings; summary, outliers, regression, decline, breakdown, compare, correlation, trend, quality, chart recommendations.
- **No invented statistics**; numeric findings come from actual computation; limitations/uncertainty should be retained.
- Optional **OpenAI-compatible external LLM** narrative enhancement via `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL`.
- External LLM receives computed facts/profile summaries, not raw rows by default. `AI_ALLOW_RAW_VALUES=false` default; when enabled, derived values/top categories may be shared. **Not full PII redaction.**
- Prompt-injection hardening marks question/findings/dataset names/values as untrusted; output rendering escapes/plain-text; but it is not a hard guarantee.
- Prompt-injection test `backend/tests/test_ai_injection.py`; remaining work notes cost monitoring and sensitive-data redaction are incomplete.
- With no provider, local computed analysis still works.

### Notebooks

- Create, list, read, update, delete notebooks; Markdown + code cell model; project ownership.
- **Cell execution is disabled by default** (`NOTEBOOK_EXECUTION_ENABLED=false`); `/notebooks/run-cell` should return `notebook_disabled`; UI hides Run.
- A restricted subprocess implementation exists but **is not a hard sandbox**. It attempts blocked imports, dunder access, file-I/O, dangerous calls, secret removal, temp cwd, timeouts, and length caps; it still may not prove filesystem/network/process isolation.
- Only enable for trusted single-tenant/self-hosted use. Untrusted multi-tenant execution requires isolated containers/namespaces, no secrets, read-only filesystems, network restrictions, resource limits, and separate sandbox identity.

### Authentication and tenancy

- Register, login, logout, logout-all, change-password; email + name; active account checks; session `jti`.
- Passwords hashed with PBKDF2-SHA256, 210k iterations, random 16-byte salt, constant-time verification; minimum password length configurable; maximum length bounded by schema.
- JWT HS256; HttpOnly `nexus_token`; SameSite cookie; secure cookies when `COOKIE_SECURE=true`; optional Bearer API authentication.
- CSRF double-submit `X-CSRF-Token` + `nexus_csrf`, exempt login/register + selected public routes; CSRF can be disabled but is not recommended.
- Persistent token invalidation using `User.token_version`, migration `003_auth_hardening`, `tv` claim; logout/logout-all/password change invalidate previously issued tokens; per-`jti` revocation also exists.
- Login/register rate limiting; global request rate limiting; optional Redis for rate limiting in production.
- Strict server-side owner checks for projects, datasets, dataset versions, queries, charts, dashboards, reports, notebooks, analyses, ML models, jobs, AI conversations, exports; no ownerless access.
- Limited-public-beta registration controls: `REGISTRATION_OPEN`, `BETA_ALLOWED_EMAILS`, `MAX_USERS`, `BETA_INVITE_CODE`, `CONTACT_EMAIL`; `REGISTRATION_OPEN=true` by default.
- **No full RBAC/sharing, organization membership enforcement, MFA, API-key auth UI, password reset, email verification enforcement, account deletion, or refresh tokens.**

### Platform

- Request IDs; duration headers; structured JSON logs; safe error responses; audit logs.
- `GET /health`, `GET /ready`, `GET /live`, `GET /metrics`, `GET /`, `GET /api/v1/openapi.json`, `GET /api/v1/docs`.
- Readiness checks DB + storage + cache; metrics include process/db/job counts without secrets/data; health endpoints are exemption-dependent for rate limiting.
- Single-worker production topology; `gunicorn --workers 1`; optional one standalone job worker; `WORKER_INLINE=true` XOR separate worker in production.
- Job lifecycle `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`, `TIMED_OUT`; progress; retries; exponential backoff; timeouts; cancellation flag; scheduling; priority; idempotency; atomic DB claiming; recovery; dead-letter listing/retry; `SQLITE`/PostgreSQL claiming; worker shutdown.
- Built-in worker task names include `ml_train`, `report_generate`, `data_export`, `demo_check`, `ping`, `cleanup`. Public report/dataset operations are often synchronous today; heavy jobs need verification per task. **Some built-in `report_generate` paths are known incomplete.**
- Atomic dataset snapshots; per-user export directory; safe export filenames; per-user isolation.
- SQLite WAL + foreign keys + busy timeout in development; PostgreSQL + pooling in production; Alembic `001_initial`, `002_jobs_lifecycle`, `003_auth_hardening`; SQLite/PostgreSQL migration checks.
- Production container builds; non-root; pinned base images; read-only operations where possible; CORS allowlist; secure headers; CSP; request body limits in production proxy; Caddy HTTPS; Docker volumes; restart; health checks.
- Release + incident docs; secrets rotation; monitoring; backup/restore verified separately; `.env`, `.env.example`, `.env.production.example`, `.gitignore`, `.dockerignore`, `LICENSE`, `CONTRIBUTING`, `CHANGELOG`, `ROADMAP`.

## Quick start

### Prerequisites

- **Python 3.11+**; Python 3.11 is pinned in production Docker images. Python 3.14 has been used for local verification.
- **Node.js 20+**; Node.js 20 is pinned in Docker. A current LTS release is recommended.
- `git`.
- Optional PostgreSQL 15/18+ for production; SQLite works for local development.
- Optional system tools required by individual formats/exports (for example XLS support, LibreOffice compatibility, or container image scanning) as documented in [troubleshooting](TROUBLESHOOTING.md).

### 1. Clone

```bash
git clone https://github.com/itlearningforreza-source/nexus-data.git
cd nexus-data
```

### 2. Backend

```bash
cd backend
python -m venv .venv
```

Linux/macOS:

```bash
source .venv/bin/activate
pip install -r requirements-dev.txt   # runtime + test tools; use requirements.txt for runtime only
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

Create `backend/.env`. The backend reads **`backend/.env`**, not repository-root `.env`, when run directly.

```dotenv
ENV=development
DEBUG=true

# Generate separate strong random values; do not use placeholders in production.
SECRET_KEY=replace_with_strong_random_value_48_chars
JWT_SECRET=replace_with_strong_random_value_48_chars
CSRF_SECRET=replace_with_strong_random_value_48_chars

DATABASE_URL=sqlite:///./nexus.db
STORAGE_PATH=./storage
CACHE_PATH=./cache
EXPORT_PATH=./exports

COOKIE_SECURE=false
COOKIE_SAMESITE=lax
CSRF_ENABLED=true
WORKER_INLINE=true
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Development secrets are auto-generated if `SECRET_KEY` / `JWT_SECRET` are missing, but sessions then change on restart. Set explicit values. Run from `backend/`:

```bash
python -m alembic upgrade head
python main.py
# or:
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Backend: `http://localhost:8000`; docs: `http://localhost:8000/api/v1/docs`; health: `http://localhost:8000/health`.

### 3. Frontend

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Frontend: `http://localhost:5173`. Vite proxies `/api` and `/health` to `http://127.0.0.1:8000`, or `VITE_API_PROXY` if set. In production builds, `VITE_API_URL` may be used by frontend callers where supported; production Docker serves the built SPA.

### 4. First run

1. Open `http://localhost:5173`.
2. Register an account. Local registration is open by default; restrict it for shared deployments.
3. Create a project.
4. Upload CSV/TSV/TXT/XLSX/XLS/JSON/JSONL/Parquet/Feather.
5. Review profile + quality; clean or transform; run SQL/statistics/ML/charts; build a report/export; restore a snapshot or reproduce from saved pipeline.

Generate secrets:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Do not commit `.env`, `backend/.env`, databases, storage, cache, exports, generated model artifacts, `.venv`, `node_modules`, or build output. `.env.example` contains placeholders only.

### Requirements-only backend quick start

```bash
cd backend
pip install -r requirements.txt
python main.py &
# separate shell:
cd ../frontend && npm install && npm run dev
```

## Docker

### Development

```bash
cp .env.example .env
# Replace every CHANGE_ME / placeholder value with your own values.
# Ensure SECRET_KEY, JWT_SECRET, CSRF_SECRET are separate strong random values.
docker compose up --build
```

- Frontend: `http://localhost:5173`
- Backend: `http://localhost:8000`
- PostgreSQL data: `postgres_data`
- Backend storage/cache/exports: `backend_storage`, `backend_cache`, `backend_exports`
- `WORKER_INLINE=true`; do not also run an external worker for the same queue.
- Repository-root `.env` supplies Docker Compose `${VAR}` interpolation; values relevant to backend are passed explicitly by compose.
- Remember `CSRF_SECRET`, `CORS_ORIGINS`, `AI_*`, registration controls are only passed where compose explicitly maps them; inspect `docker-compose.yml`.

### Production

```bash
cp .env.production.example .env
# Required: DATABASE_URL or POSTGRES_PASSWORD; SECRET_KEY; JWT_SECRET; CSRF_SECRET;
# CORS_ORIGINS; POSTGRES_USER/POSTGRES_DB if changed; CADDY_DOMAIN; CONTACT_EMAIL.
# ENV=production, DEBUG=false, COOKIE_SECURE=true, CSRF_ENABLED=true, WORKER_INLINE=false.
docker compose -f docker-compose.prod.yml up --build
```

Production includes backend + frontend + PostgreSQL + **one** worker + Caddy HTTPS reverse proxy. Set `CADDY_DOMAIN`, `CONTACT_EMAIL`, `CORS_ORIGINS`, and `MAX_UPLOAD_MB=200` as appropriate. Run `alembic upgrade head` according to `docs/DEPLOYMENT.md`, take backups before migration, and verify `/health`, `/ready`, `/live`, `/metrics`, logs, TLS, firewall, and backups.

**Supported topology: exactly one backend API worker + at most one standalone job worker.** `WORKER_INLINE=false` + one worker; `WORKER_INLINE=true` + no external worker. `gunicorn --workers 1`. Horizontal scaling requires shared revocation/session/rate-limit/workbook state, shared artifacts, shared secrets, testing, and is not currently claimed.

## Project structure

```text
nexus-data/
├── backend/
│   ├── main.py                 FastAPI app, middleware, health, metrics, routers
│   ├── app/
│   │   ├── api/                endpoints + dependencies
│   │   ├── core/               config, DB, security, errors, jobs, logging
│   │   ├── models/             SQLAlchemy entities
│   │   ├── repositories/       tenant-scoped dataset/project access + Parquet loading
│   │   ├── schemas/            Pydantic schemas
│   │   ├── services/           data engine, cleaning, pipeline, stats, ML, SQL,
│   │   │                       charts, reports, spreadsheets, AI, notebooks, exports
│   │   └── workers/            standalone DB-claiming worker
│   ├── alembic/                migrations
│   ├── tests/                  backend + security + numerical + regression tests
│   ├── scripts/                operational scripts
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/
│   ├── src/pages/              routes/pages
│   ├── src/components/         UI, charts, layout, dataset components
│   ├── src/lib/                API, features, formatting, types
│   ├── src/store/              Zustand auth/UI state
│   └── src/...                 React + Vite + TypeScript + Tailwind app
├── docs/                       deeper architecture, API, operations, security docs
├── generate_nexus_data.py      at repository root of outer workspace when present;
│                               separate MINIMAL skeleton generator, not this app
├── Caddyfile
├── docker-compose.yml
├── docker-compose.prod.yml
├── .env.example
├── .env.production.example
└── README.md
```

The `generate_nexus_data.py` reference applies to the parent workspace when that script is present; it does not generate the full Nexus Data application.

## Configuration

Copy `.env.example` for Docker or `.env.production.example` for production. Copy values into `backend/.env` for direct backend use. Never commit real secrets. Values shown here are names, not valid production secrets.

### Core

| Variable | Default / purpose |
|---|---|
| `APP_NAME` | `Nexus Data`. |
| `ENV` | `development`; use `production` for production validation. |
| `DEBUG` | `true` in source default; **`DEBUG=false` in production**. |
| `DATABASE_URL` | SQLite `backend/nexus.db`; PostgreSQL `postgresql://user:pass@host:port/db`. |
| `SECRET_KEY` | Required strong value in production; separate secret. |
| `JWT_SECRET` | Required strong value in production; JWT HS256 signing secret. |
| `JWT_ALGORITHM` | `HS256`; other algorithms are not implemented. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `10080` (7 days). |
| `PASSWORD_MIN_LENGTH` | `8`. |
| `STORAGE_PATH` | `backend/storage`; canonical + incoming data. |
| `CACHE_PATH` | `backend/cache`; profile cache + persisted model directory. |
| `EXPORT_PATH` | `backend/exports`; per-user generated exports. |
| `MAX_UPLOAD_MB` | `200`. |
| `WORKER_INLINE` | `true` dev; `false` + standalone worker production. |

### Cookies, CSRF, CORS, rate limiting

- `COOKIE_NAME=nexus_token`
- `CSRF_COOKIE_NAME=nexus_csrf`
- `COOKIE_SECURE=false` dev; **`true` production**
- `COOKIE_SAMESITE=lax`; `strict` / `none` supported; `none` requires secure
- `CSRF_ENABLED=true`; `CSRF_SECRET` required in production when enabled
- `CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173`; explicit production allowlist; no `*`
- `RATE_LIMIT_ENABLED=true`
- `RATE_LIMIT_MAX=200`
- `RATE_LIMIT_WINDOW_SECONDS=60`
- `REDIS_URL`; optional production Redis rate limiting; not used for revocation/workbook persistence
- `CSP_ENABLED=true`; inspect current CSP hardening status in `SECURITY.md`
- `AUDIT_ENABLED=true`

### Limited-beta registration

- `REGISTRATION_OPEN=true`; set `false` for closed registration.
- `BETA_ALLOWED_EMAILS=a@example.com,b@example.com`; optional allowlist.
- `BETA_INVITE_CODE`; optional invite when registration is closed; generate strong random value.
- `MAX_USERS=0`; `0` unlimited; positive value caps total users.
- `CONTACT_EMAIL`; operator contact.

### AI Analyst

- `AI_API_KEY`; blank disables external provider.
- `AI_BASE_URL`; OpenAI-compatible base URL, e.g. `https://api.openai.com/v1`.
- `AI_MODEL=gpt-4o-mini`.
- `AI_ALLOW_RAW_VALUES=false`; leave false unless sharing derived raw/category values with provider is acceptable.
- `AI_ENABLED` is a source-level flag but current request gating checks `AI_API_KEY` + `AI_BASE_URL`; rely on those two plus provider test.

### Notebooks

- `NOTEBOOK_EXECUTION_ENABLED=false`; do not enable for untrusted users.
- Notebook cell maximum length; execution timeout; `_minimal_env` removes secrets from subprocess environment.
- `NOTEBOOK_EXECUTION_ENABLED=true` is suitable only for trusted single-tenant/self-hosted deployments after security review.

### Frontend

- `VITE_API_PROXY`; dev proxy target.
- `VITE_API_URL`; optional API base in callers that read it; production Docker currently serves built SPA and reverse-proxy `/api`.
- `PUBLIC` / `VITE_*` values are exposed to browser; never put secrets in them.

## Database and migrations

### SQLite development

```bash
cd backend
python -m alembic upgrade head
```

Default DB path `backend/nexus.db`. SQLite enables WAL journal mode, foreign keys, busy timeout, connection reuse, and check-on-connect. SQLite is for local development; production recommends PostgreSQL. In development `init_db()` can `create_all`, but migration discipline is recommended. Production uses Alembic only.

### PostgreSQL production

```bash
export DATABASE_URL='postgresql://nexus:CHANGE_ME@127.0.0.1:5432/nexus_data'
cd backend
python -m alembic upgrade head
```

Required PostgreSQL driver `psycopg2-binary`. Use a strong generated DB password; URL-encode reserved password characters. The production Compose topology can create its own `postgres` service; in that case `DATABASE_URL` host is `db`.

Migration heads in this repo:

1. `001_initial` — application schema.
2. `002_jobs_lifecycle` — job lifecycle, retries, scheduling, timeouts, worker identity, indexes.
3. `003_auth_hardening` — persistent `users.token_version`, server_default `0`, backfill.

Typical maintenance:

```bash
python -m alembic current
python -m alembic history
python -m alembic upgrade head
python -m alembic downgrade -1   # only after backup; not a production shortcut
```

Run `alembic upgrade head`, not just `Base.metadata.create_all`, for existing production databases. Backup before migration. Keep schema + application deploy ordering reviewed. Do not use `git checkout`, `down -v`, or destructive volume commands for rollback.

### Data storage model

- **Database:** relational metadata, users, projects, datasets, versions, transformations, SQL, charts, dashboards, analyses, ML runs/models, reports, notebooks, jobs, audit, snippets, favorites, history.
- **Canonical data:** `STORAGE_PATH/canonical/<file_id>.parquet`.
- **Original incoming uploads:** `STORAGE_PATH/incoming/<uuid><ext>`; removal on parse failure exists; verify retention policy for successful/deleted uploads.
- **Profile cache:** `CACHE_PATH/profile_<dataset_id>_v<version>.json`.
- **Persisted ML artifacts:** `CACHE_PATH/models`, trusted joblib; owner checks apply to API retrieval/prediction; protect filesystem permissions.
- **Exports:** `EXPORT_PATH/<user_id>/<safe-generated-name>`.
- Every transform/clean creates a new canonical snapshot + `DatasetVersion`; restore copies an old snapshot forward as a new version. Full disk cleanup on dataset/project deletion should not be assumed unless verified in current code.

## API overview

All API routes use `/api/v1`. Browser clients use `credentials: include`; state-changing cookie-auth requests require `X-CSRF-Token`. Bearer-token API clients are supported; CSRF exemption applies when no auth cookie is present. See [API documentation](API_DOCUMENTATION.md) for request/response schemas.

### Authentication

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/logout`
- `POST /api/v1/auth/logout-all`
- `POST /api/v1/auth/change-password`
- `GET /api/v1/auth/me`
- `GET /api/v1/users/me`; `PATCH /api/v1/users/me`

### Projects

- `GET /api/v1/projects`; `POST /api/v1/projects`
- `GET /api/v1/projects/{project_id}`; `PATCH`; `DELETE`
- `POST /api/v1/projects/{project_id}/duplicate`
- project counts; archive/favorite fields; owner-only access.

### Datasets

- `POST /api/v1/datasets/upload`
- `POST /api/v1/datasets/import-demo`; `GET /api/v1/datasets/demo-list`
- `GET /api/v1/datasets`; `GET /api/v1/datasets/{dataset_id}`; `PATCH`; `DELETE`
- `POST /api/v1/datasets/{dataset_id}/preview`
- `GET /api/v1/datasets/{dataset_id}/profile?refresh=false`
- `POST /api/v1/datasets/{dataset_id}/clean`
- `POST /api/v1/datasets/{dataset_id}/transform`
- `GET /api/v1/datasets/{dataset_id}/versions`
- `POST /api/v1/datasets/{dataset_id}/restore/{version_id}`

Clean request `operations`, optional `note`; transform request `steps`, optional `note`; safe per-user/project checks. Profile refresh invalidates/recomputes cache when `refresh=true`. Dataset update supports name/description/tags/favorite; `DatasetColumn` metadata is generated from current columns.

### SQL

- `POST /api/v1/sql/run`
  - `sql`, `dataset_ids`, `project_id`, `save`, `save_name`, `limit`
  - returns `columns`, `rows`, `row_count`, `truncated`, `execution_time_ms`, `byte_size`, optional `query_id`
- `POST /api/v1/sql/snapshot`
- `GET /api/v1/sql/schema`
- `GET /api/v1/sql/queries`; `GET /api/v1/sql/history`; `GET /api/v1/sql/snippets`

### Charts + dashboards

- `POST /api/v1/charts/build`; `POST /api/v1/charts/save`; `GET /api/v1/charts/saved`
- `GET /api/v1/charts/recommend`; `GET /api/v1/charts/schema`
- Dashboard CRUD + layout + elements where implemented; see `backend/app/api/endpoints/dashboards.py`.
- Chart `config`, `name`, `chart_type`, `dataset_id`, aggregation, dimensions/measure, limit, sort; saved output `data` + config.

### Statistics + ML

- `GET /api/v1/statistics/descriptive`
- `GET /api/v1/statistics/correlation`
- `POST /api/v1/statistics/test`
- `GET /api/v1/statistics/linear-regression`
- `GET /api/v1/statistics/time-series`
- `GET /api/v1/statistics/history`
- `POST /api/v1/ml/train`
- `GET /api/v1/ml/models`
- `POST /api/v1/ml/persist`
- `POST /api/v1/ml/predict`
- `GET /api/v1/ml/tasks`

Statistical test names implemented by `STAT_TESTS`: `ttest`, `anova`, `chi_square`, `mann_whitney`, `wilcoxon`, `kruskal`. `ttest` params include `column`, `group`, `mu`, `paired`; `anova` uses `value`, `groups`; chi-square uses `col_a`, `col_b`. Consult schemas because FastAPI validation applies.

### Spreadsheet

- `POST /api/v1/spreadsheet/workbook`
- `GET /api/v1/spreadsheet/workbook/{workbook_id}`
- `POST /api/v1/spreadsheet/workbook/{workbook_id}/evaluate`
- `POST /api/v1/spreadsheet/workbook/{workbook_id}/cell`
- `POST /api/v1/spreadsheet/workbook/{workbook_id}/recalculate`
- `GET /api/v1/spreadsheet/workbook/{workbook_id}/dependencies`
- named-range create/list; autocomplete; `GET /api/v1/spreadsheet/functions`

**Caution:** current workbooks are in-process, not DB/XLSX persistent; single-worker only. Ownership + recalc + frontend wiring are known current issues, not assumed complete.

### Reports + exports

- Report CRUD; `POST /api/v1/reports/{report_id}/preview`; `POST /api/v1/reports/{report_id}/export?format=html|pdf`
- `POST /api/v1/export`; `GET /api/v1/export/download/{fname}`
- Export formats `csv`, `tsv`, `json`, `xlsx`, `parquet`, `html`.
- CSV/TSV formula injection prefixing; HTML escaping; safe output name; per-user download directory; **no arbitrary server path download**.
- Generated output is not auto-expired unless an operator retention job removes it.

### AI

- `POST /api/v1/ai/conversations`; `GET` list; `GET /{conversation_id}`; `POST /{conversation_id}/rename`
- `POST /api/v1/ai/ask`
- Rule-based computation first; optional external LLM only rephrases/enhances computed findings; no claimed raw-data inspection when disabled.

### Notebooks

- `GET/POST /api/v1/notebooks`; `GET/PATCH/DELETE /api/v1/notebooks/{notebook_id}`
- `GET /api/v1/notebooks/execution-status`
- `POST /api/v1/notebooks/run-cell`; returns disabled error by default.

### Jobs + operations

- `GET /api/v1/jobs`; `GET /api/v1/jobs/{job_id}`
- `GET /health`, `GET /ready`, `GET /live`, `GET /metrics`, `GET /`
- Request `X-Request-ID`; `X-Duration-Ms`; `X-RateLimit-*` where rate limiting applies.
- Structured `AppError`, `ValidationError`, `AuthError`, `ForbiddenError`, `NotFoundError`, `ConflictError`, `RateLimitError`, `DataProcessingError`, `SQLSafetyError`.
- **Known:** `AppError` callers using `code=` / `status_code=` need constructor alignment; verify specific error responses rather than assuming every failure has intended status.

## Workers and jobs

Run standalone worker only when `WORKER_INLINE=false`:

```bash
cd backend
python -m app.workers.worker_runner --poll 2.0 --worker-id worker-1
```

Options include `--max-jobs`, `--cleanup-interval`, `--recovery-interval`. `max_jobs` controls jobs per poll; topology still allows only one worker. Graceful SIGTERM/SIGINT shutdown. Same DB, storage/cache/export paths, `SECRET_KEY`, `JWT_SECRET`, `CSRF_SECRET`, `CORS_ORIGINS`, `DATABASE_URL`, and other needed env vars as API.

Lifecycle:

```text
QUEUED → RUNNING → COMPLETED
                ├→ FAILED       (retry scheduled with backoff until max_retries)
                ├→ TIMED_OUT
                └→ CANCELLED
```

- `claim_next_job` uses SQLite `UPDATE ... RETURNING`; PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED`.
- Atomic claim prevents duplicate claiming; exactly one of `WORKER_INLINE` or standalone worker runs a job.
- `scheduled_at`, `priority`, `created_at`, `timeout_seconds`, `retry_count`, `max_retries`, `retry_at`, `worker_id`, `cancel_requested`, `result`, `error`, `progress`.
- Retry uses exponential backoff; failed-job listing/retry; stale job recovery; abandoned `RUNNING` recovery; timeout enforcement; retention `cleanup_stale_jobs`.
- `cancel_job`: queued cancellation; running uses cooperative `cancel_requested`, not forced kill.
- `release_job`; `request_cancel`; `get_queue_stats`; `get_job_status`; `dispatch_job`; `create_job`; `update_job`.
- `create_job` idempotency checks `idempotency_key` when supplied. Do not infer exactly-once side effects without handler-specific testing.
- Production Docker worker uses same `Dockerfile.prod`, persistent volumes, health/restart, memory limits; one worker.

## Testing and quality checks

### Backend

```bash
cd backend
python -m pytest tests/ -q
python -m pytest tests/test_stats_validation.py -q
python -m pytest tests/test_stats.py -q
python -m pytest tests/test_formula_engine.py tests/test_formula_validation.py -q
python -m pytest tests/test_tenant_isolation.py -q
python -m pytest tests/test_auth_security.py -q
python -m pytest tests/test_auth_persistent_revocation.py -q
python -m pytest tests/test_ai_injection.py -q
python -m pytest tests/test_security_fuzz.py -q
```

Current locally verified baseline on Python 3.14.8: **316 passed**. Production Docker uses Python 3.11; CI uses Python 3.11 + Node 20. There are **31 warnings** in local output; they are not necessarily failures. `tests/test_stats_validation`, `tests/test_stats`, `tests/test_ml_validation`, `tests/test_ml`, formula, security, tenant, jobs, reports, datasets, SQL, worker, spreadsheet, notebook, and econometrics tests are included in discovery; inspect `backend/tests/` for exact scope.

Dependency + code quality:

```bash
python -m pip_audit -r requirements.txt
python -m ruff check app tests      # optional; not currently CI-gating
python -m compileall -q app main.py
python -m alembic upgrade head     # migration check on clean DB
```

### Frontend

```bash
cd frontend
npm ci
npm run build                     # tsc + vite production build
npm run preview
npm run lint                      # see known ESLint setup status below
```

Current locally verified `npm run build`: **passed**. Vite reports a non-fatal shared-chunk warning. Frontend test runner (Vitest/Playwright/React Testing Library) is **not currently configured**. `npm run lint` script exists, but ESLint + config are not verified in this repository; do not claim lint passes until installed and configured.

### CI

`.github/workflows/ci.yml`, plus `docs/CI.md`, runs backend compile, migration check, tests, pip-audit, secret scan; frontend typecheck+build; container build. Gitleaks + container scan + real CI runner + image scan remain operator checks. Add Ruff + ESLint + frontend tests + production smoke + security regression gates before stronger claims.

## Production deployment

### Fail-closed production settings

```dotenv
ENV=production
DEBUG=false
SECRET_KEY=<strong-random-48>
JWT_SECRET=<strong-random-48>
CSRF_SECRET=<strong-random-48>
CSRF_ENABLED=true
COOKIE_SECURE=true
COOKIE_SAMESITE=lax
CORS_ORIGINS=https://app.example.com
DATABASE_URL=postgresql://nexus:<strong-random-password>@db:5432/nexus_data
STORAGE_PATH=/app/storage
CACHE_PATH=/app/cache
EXPORT_PATH=/app/exports
WORKER_INLINE=false
```

Validation rejects missing/weak production secrets, `DEBUG=true`, invalid CORS wildcards, missing CSRF secret when CSRF is enabled, invalid SameSite, invalid token expiry. It may warn rather than reject SQLite. Currently do not rely on length checks alone: replace template `CHANGE_ME...` placeholders; verify `COOKIE_SECURE` at operator level. `COOKIE_SECURE` itself is required by deployment policy and production compose, though current `validate_production()` should be checked before claiming app-enforced fail-closed.

### Reverse proxy

- Serve HTTPS; set `CADDY_DOMAIN`; `COOKIE_SECURE=true`; secure HSTS; correct `CORS_ORIGINS`.
- Production Compose binds backend + frontend + DB to localhost / internal network; Caddy exposes 80/443. `Caddy` `request_body max_size 200MB`; match `MAX_UPLOAD_MB`.
- Configure trusted proxy headers + client IP handling for accurate rate limiting; verify behind Caddy.
- Do not expose DB; rotate historical exposed secrets; purge backups/logs as incident policy; revoke provider keys.
- Single worker only.

### Health + monitoring

```bash
curl -f http://localhost:8000/health
curl -f http://localhost:8000/ready
curl -f http://localhost:8000/live
curl -f http://localhost:8000/metrics
```

Monitor `nexus_up`, `nexus_db_up`, queued/running/failed/timed-out jobs, requests, 5xx, CPU/RAM/disk, `backend_storage`, `postgres_data`, `caddy_data`; scrape logs safely. Logs must not contain passwords, tokens, secrets, private dataset contents, or sensitive uploads. `/metrics` contains operational counts only; verify authentication at edge if required.

See [deployment](DEPLOYMENT.md), [deployment topology](docs/DEPLOYMENT_TOPOLOGY.md), [live deployment](docs/DEPLOYMENT_LIVE.md), [monitoring](docs/MONITORING.md), [release checklist](docs/LAUNCH_CHECKLIST.md), [release notes](docs/RELEASE_NOTES.md), [Caddyfile](Caddyfile).

## Backup and restore

Backup **database + `STORAGE_PATH` + `CACHE_PATH`/models if needed + exports if policy requires + secrets separately + Caddy data if certificates need migration**. Exports are not auto-expired. App backups do not imply deleted data is removed from older backups.

Recommended production procedure:

```bash
# Stop writes; drain jobs; take matching DB + file snapshots.
pg_dump --format=custom --file=nexus_db.dump "$DATABASE_URL"
# Archive backend_storage with matching point-in-time policy.
# Restore into isolated DB + storage; run `alembic upgrade head`; verify relationships.
```

Detailed verified PostgreSQL 18.6 restore evidence: [docs/BACKUP_RESTORE_VERIFIED.md](docs/BACKUP_RESTORE_VERIFIED.md). General procedure: [docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md); `backend/scripts/verify_backup_restore.sh`. Backup schedule, RPO/RTO, retention, encryption, key custody, restore drills, rollback, corrupted/truncated rejection, and app-on-restored verification are operator responsibilities. Never test restore against production.

## Security and privacy

Read [SECURITY.md](SECURITY.md), [privacy](docs/PRIVACY.md), [terms](docs/TERMS.md), [cookies](docs/COOKIES.md), [data retention](docs/DATA_RETENTION.md), [secrets rotation](docs/SECRETS_ROTATION.md).

- No committed real secrets; placeholders in examples; `.gitignore` + `.dockerignore`; rotate historical exposure; don't log secrets.
- Tenant isolation server-side; per-user projects/datasets/exports/jobs/AI; safe filename; path traversal protection; safe SQL; safe formula parsing; safe rendering; upload checks; size limits; XLSX decompression-bomb checks where implemented; CSV/Excel formula injection mitigation; safe HTML; sandboxed report preview where used.
- Upload ownership, parser safety, file retention, malware scanning, per-user quota, and organization RBAC should not be assumed unless verified.
- No telemetry; external LLM is opt-in. If enabled, inspect exactly which computed/derived facts are sent; `AI_ALLOW_RAW_VALUES=false` reduces raw value exposure but is **not full PII redaction**.
- `.env`, local DB, generated `storage`, `cache`, `exports`, model artifacts are private; `.env.example` is not secret. `chmod 600 backend/.env` on shared hosts.
- **Current known security gaps** are listed below and in `docs/REMAINING_WORK`; passing tests alone doesn't prove production readiness.

## Known limitations

### Currently verified defects / incomplete paths to not mistake for complete features

- **Spreadsheet ownership:** `_workbooks` access checks authentication but not workbook `owner_id`; a known workbook ID may permit cross-tenant read/write. Add per-user ownership + tests.
- **Spreadsheet recalculation:** formula preservation, clearing formula on value overwrite, computed-value write behavior, dependency extraction, frontend `setCell`, recalc ordering, `addSheet`, and formula display require verification/fixes.
- **Spreadsheet frontend:** `evaluateFormula` is pure; current formula submit does not reliably call `setCell`, persist plain value/formula, or recalc dependents.
- **Spreadsheet CSV:** client-side CSV exporters in `Spreadsheet`, `DataTable`, `SqlWorkbench` need complete formula-injection sanitization + header escaping. Backend exporters are separate.
- **HTML report export:** `report_export_html()` has `html` local variable shadowing imported `html`; `html.escape(...)` for title/generated-at can raise `UnboundLocalError`. Verify/fix.
- **Report worker:** `_handle_report_generate()` contains `_uid`, `_html` references; `_handle_report_generate` must not be assumed runnable. `report_generate` may not currently be dispatched by public reports routes.
- **`AppError`:** runtime callers passing `code=` / `status_code=` require constructor support; affects login/register rate limit, limited-beta registration, notebook disabled error.
- **Expression + SQL resource exhaustion:** restricted `safe_arithmetic` does not cap `**`; SQL read-only does not imply query timeout; `limit` needs strict server clamping; shared single-worker deployment is vulnerable to DoS.
- **Pipeline join/union:** implemented `apply_step`, but public `/datasets/{id}/transform` injection of right dataset + `on`/`how` + ownership checks must be verified.
- **`remove_outliers`:** current `mask & s.between(lo,hi)` drops NaN rows; confirm policy / fix if missing values must survive.
- **Non-finite output:** NaN/Infinity paths in profile, stats, charts, SQL, JSON/XLSX exports need explicit conversion to `null`, error, or domain value.
- **Dataset deletion:** DB cascades don't automatically imply original/canonical/version/cache/ML/export file removal; verify retention implementation.
- **Project duplication:** currently copies canonical current dataset snapshot but does not fully copy `DatasetColumn`, `DatasetVersion`, charts/dashboards/reports/notebooks, or all metadata.
- **Reports:** verify HTML + PDF output and `_render_sections` for NaN/Infinity, chart/table shapes, empty sections, escaping, PDF Unicode/fonts, truncation.
- **Statistics:** constant/all-null, paired NaN alignment, infinities, singular/collinear designs, `dof`, empty data, NaN output can fail or return not-applicable; test per test.
- **`_render_answer` / AI:** computed facts + optional LLM; not full causal inference; output numeric claims require verification; no raw-value full privacy guarantee.
- **CSP + CSRF hardening:** current CSP contains `'unsafe-inline' 'unsafe-eval'` in script-src in app middleware; verify production proxy override. CSRF currently verifies server-generated token value; verify cookie matching + per-session binding before claiming classic per-session double-submit.
- **Rate limiting:** in-memory fallback; per-process; proxy client IP + `user_id`; cleanup; Redis atomicity; restart reset; single worker. Persistent `token_version` helps revocation but not multi-worker shared session/workbook/rate limit.
- **Production validation:** verify placeholder rejection, `COOKIE_SECURE`, `CSRF`, `SameSite`, `CORS`, `SECRET_KEY`, `JWT_SECRET`, `CSRF_SECRET`, secret strength, production database choice, pinned dependency lockfile.
- **Secrets:** historical `.env`, `supersecretkey`, `superjwtsecret`, `nexus_password`, previously exposed secrets require external rotation; git history is not automatically rewritten.

### Scope limitations

- Not full Excel; spreadsheet subset + separate documented `docs/SPREADSHEET_LIMITS`.
- No full RBAC, sharing, organization teams, multi-user collaboration, real-time collaboration.
- No password reset, account deletion, refresh token, email verification enforcement, MFA, API-key management.
- No public SaaS / horizontal scaling; single-worker; no SLA/certification; no guaranteed uptime.
- No automated retention/expiry for exports unless operator job; no automatic backups; no account deletion; no full GDPR/SOC2/ISO.
- No streaming ETL / distributed execution; full-data pandas + DuckDB; `Polars` optional service not fully wired; no guarantee for 10M+ / 200MB memory / 1M+ runtime; measured profiles are not universal benchmarks.
- No full econometrics/causal/quant public API; no causal claims; no model registry + versioning + A/B + monitoring; clustering/anomaly persistence limitations.
- Notebooks disabled; restricted subprocess not hard sandbox.
- No hardened OS-level sandbox for arbitrary user code; no macros; no external workbook references.
- No full accessibility/WCAG audit; no full internationalization; no hardened container image scan claimed; no public domain/live URL claimed.
- No automated testing of every advanced module; `RELEASE_READINESS` distinguishes verified core vs limited advanced coverage.

### Environment/configuration caveats

- Direct backend reads `backend/.env`; repo root `.env` is for Docker Compose interpolation + container env, not a substitute when running `python main.py` from `backend`. Check which value wins in process environment vs `.env`.
- Several older docs conflict; prefer source + current `docs/REMAINING_WORK` + `docs/RELEASE_NOTES` + this README. `REMEDIATION_SUMMARY.md`, older `AUDIT_REPORT.md`, and historical notes are not current evidence.
- Production `CSRF_SECRET`, `CSRF`, `COOKIE_SECURE`, `SECRET_KEY`, `JWT_SECRET`, `CORS`, `CADDY`, `POSTGRES`, `AI`, registration vars must match actual compose passthrough.
- `.env.example` template `CHANGE_ME...` placeholders must all be replaced; merely having a string of sufficient length does not guarantee strength.

## Roadmap

Short-term verified roadmap themes (see [ROADMAP.md](ROADMAP.md), `docs/REMAINING_WORK.md`, `docs/BETA.md`):

- Close current known bugs above; add regression tests; run CI + security + numerical + browser + production smoke.
- **P0:** spreadsheet tenant isolation; resource exhaustion; error semantics; secure config; persistent revocation hardening; AI injection + sensitive-data redaction + cost monitoring; remaining security items.
- **P1:** formula recalc + spreadsheet parity; ETL join/union + data validation; causal inference + econometrics validation; ML evaluation + model registry; profile correctness.
- **P1:** async jobs for profile/clean/transform/ML/report/SQL; progress; cancellation; retries; scheduling; quotas.
- **P1:** complete deletion + retention + backups; profile cache; file lifecycle.
- **P2:** password reset + account deletion + refresh + MFA; organization/team RBAC + sharing; audit exports.
- **P2:** persistence + multi-worker; shared revocation/session/rate-limit/workbook; distributed queues; PostgreSQL; caching; scale; load tests.
- **P2:** streaming ETL + partial profiles; large files; sampled/duckdb; pipeline reuse; data catalog; lineage; data quality.
- **P2:** integrations + connectors; cloud storage; APIs; DBs; marketplace; optional ML XGBoost/LightGBM/CatBoost; model serving + versioning; MLflow; A/B.
- **P2:** econometrics/causal + quant finance public endpoints; notebook isolated execution; sandbox hardening.
- **P2:** reports + spreadsheet outputs; dashboards; sharing; templates; scheduled reports.
- **Not planned** (see roadmap): full Excel compatibility, real-time collaboration, public SaaS, scope creep.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md), [development](DEVELOPMENT.md), [testing](TESTING.md), [architecture](ARCHITECTURE.md), and the conventions in `docs/`.

1. Create a branch from `master`; use a focused change; keep unrelated changes out.
2. Follow existing structure, naming, formatting, error model, tenant checks, migration patterns, honesty/no-fake-functionality rules.
3. Add backend tests; numerical tests vs reference; frontend tests; security + tenant + regression; update schemas + migration + docs + changelog.
4. Run backend full test suite, frontend build, lint, migration check, audit, smoke; report exactly what ran + failed + skipped.
5. Never commit secrets, generated exports, datasets, DBs, model artifacts; never weaken security test to make test pass. Fix root cause.
6. For hard-to-undo Git operations, check current state; no force-push, history rewriting, `down -v`, production changes without explicit approval.

Bug reports should include version/commit, environment, reproduction, expected vs actual, logs with secrets/data removed, tests, known limitations. Security issues: follow [SECURITY.md](SECURITY.md); do not publish secrets or exploit details in public issues.

## Documentation

### Core

- [Architecture](ARCHITECTURE.md)
- [Installation](INSTALLATION.md) *(check env-path/version notes against current source)*
- [Development](DEVELOPMENT.md)
- [API reference](API_DOCUMENTATION.md)
- [Database schema](DATABASE_SCHEMA.md)
- [Data engine](DATA_ENGINE.md)
- [Statistical methods](STATISTICAL_METHODS.md)
- [Formula engine](docs/FORMULA_ENGINE.md)
- [Spreadsheet limits](docs/SPREADSHEET_LIMITS.md)
- [Testing](TESTING.md)
- [Troubleshooting](TROUBLESHOOTING.md)
- [Contributing](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)
- [Roadmap](ROADMAP.md)

### Deployment + operations

- [Deployment](DEPLOYMENT.md)
- [Deployment topology](docs/DEPLOYMENT_TOPOLOGY.md)
- [Production release checklist](docs/LAUNCH_CHECKLIST.md)
- [Deployment live notes](docs/DEPLOYMENT_LIVE.md)
- [CI](docs/CI.md)
- [Monitoring](docs/MONITORING.md)
- [Backup + restore](docs/BACKUP_RESTORE.md)
- [Backup + restore verified](docs/BACKUP_RESTORE_VERIFIED.md)
- [Secrets rotation](docs/SECRETS_ROTATION.md)
- [Security](SECURITY.md)
- [Data retention](docs/DATA_RETENTION.md)

### Product + honesty

- [Limited public beta](docs/BETA.md)
- [Release readiness](RELEASE_READINESS.md)
- [Release notes](docs/RELEASE_NOTES.md)
- [Remaining work](docs/REMAINING_WORK.md)
- [AI Analyst](docs/AI_ANALYST.md) *(check source; some contract statements are ahead of implementation)*
- [Econometrics](docs/ECONOMETRICS.md)
- [Quantitative finance](docs/QUANT_FINANCE.md)
- [ML](docs/ML.md)
- [Privacy](docs/PRIVACY.md)
- [Terms](docs/TERMS.md)
- [Cookies](docs/COOKIES.md)
- [License](LICENSE)

## License

**MIT.** See [LICENSE](LICENSE). Privacy + terms are separate and do not replace legal review. No SOC2/ISO/GDPR certification is claimed.

---

**Nexus Data** — local-first analytics; honest limitations; reproducible data work; trusted, tenant-safe operation requires completing current hardening items.
