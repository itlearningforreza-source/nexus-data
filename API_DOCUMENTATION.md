# API Documentation

Base URL: `http://localhost:8000/api/v1` (backend) or `http://localhost:5173/api/v1` (frontend dev proxy).

Auth: cookie `nexus_token` (set on `/api/v1/auth/login|register`) or `Authorization: Bearer <token>`. All authenticated endpoints return `401` without credentials; state-changing requests require the `X-CSRF-Token` header matching the `nexus_csrf` cookie.

## Authentication

| Method | Path | Description |
|---|---|---|
| POST | `/auth/register` | Register; sets auth + CSRF cookies. Returns `{access_token, token_type, user}` |
| POST | `/auth/login` | Login; sets cookies. Returns `{access_token, user}` |
| POST | `/auth/logout` | Logout; revokes token (server-side), clears cookies |
| POST | `/auth/change-password` | Change password (requires `current_password`) |
| GET | `/auth/me` | Current user |

## Projects

| Method | Path | Description |
|---|---|---|
| GET | `/projects` | List projects (tenant-filtered) |
| POST | `/projects` | Create project: `{name, description?}` |
| GET | `/projects/{id}` | Project detail + counts |
| PATCH | `/projects/{id}` | Update `{name, description, is_archived, is_favorite}` |
| DELETE | `/projects/{id}` | Delete project (cascade) |
| POST | `/projects/{id}/duplicate` | Duplicate project + datasets |

## Datasets

| Method | Path | Description |
|---|---|---|
| POST | `/datasets/upload` | Upload file (multipart: `file`, `project_id`); validated; returns `{dataset, preview}` |
| POST | `/datasets/import-demo` | Import demo dataset (`students`, `sales`, `ecommerce`, ...) |
| GET | `/datasets/demo-list` | List available demos |
| GET | `/datasets` | List datasets (tenant-filtered) |
| GET | `/datasets/{id}` | Dataset + columns |
| DELETE | `/datasets/{id}` | Delete dataset |
| PATCH | `/datasets/{id}` | Update name/description/tags/favorite |
| POST | `/datasets/{id}/preview` | `{start?, limit?}` — 100 rows max, JSON-safe |
| GET | `/datasets/{id}/profile` | Schema/dtype/null/quality profile (cached per version) |
| POST | `/datasets/{id}/clean` | Apply cleaning ops: `{operations: [{op, params}], note?}` |
| POST | `/datasets/{id}/transform` | Apply pipeline steps: `{steps: [{op, params}], note?}` |
| GET | `/datasets/{id}/versions` | Version history |
| POST | `/datasets/{id}/restore/{version_id}` | Restore a previous version |

Supported clean ops: `remove_duplicates, fill_missing, drop_missing, ffill, bfill, interpolate, replace_values, regex_replace, trim, lowercase, uppercase, titlecase, parse_dates, fix_dtype, normalize_categories, detect_outliers, remove_outliers, winsorize, clip, drop_column`.

Supported pipeline ops: `select, filter, rename, calculate, aggregate, join, union, pivot, unpivot, sort, group, normalize, encode, sample, dropna, fillna, slice`.

## SQL

| Method | Path | Description |
|---|---|---|
| POST | `/sql/run` | Execute allowlisted read-only SQL: `{sql, dataset_ids, limit?}` — max 5000 rows |
| GET | `/sql/schema` | Schema browser (tenant-filtered) |
| GET | `/sql/queries` | Saved queries (own) |
| GET | `/sql/history` | Recent unsaved queries (own) |
| POST | `/sql/snapshot` | Save query history |
| GET | `/sql/snippets` | Saved snippets (own) |

Allowed first keywords: `SELECT, WITH, EXPLAIN, VALUES, SHOW, DESCRIBE, PRAGMA`. DDL/DML/transactions/file-I/O blocked → `SQLSafetyError` (400).

## Statistics (`/statistics/*`)

| Method | Path | Description |
|---|---|---|
| GET | `/descriptive?dataset_id=&columns=` | Mean/median/mode/std/var/quantiles/skew/kurtosis/... |
| GET | `/correlation?dataset_id=&columns=&method=pearson|spearman|kendall` | Correlation matrix + pairs |
| POST | `/test` | `{test, params}` — ttest, anova, chi_square, mann_whitney, wilcoxon, kruskal |
| GET | `/linear-regression?dataset_id=&target=&features=` | OLS coefficients, R², CI, p-values |
| GET | `/time-series?dataset_id=&date_col=&value_col=&freq=D&window=7` | Resampled series + trend |
| GET | `/history?dataset_id=` | Analysis history |

## ML (`/ml/*`)

| Method | Path | Description |
|---|---|---|
| POST | `/train?dataset_id=&target=` | Train models: `{features?, task?, algorithms?, test_size?}` |
| GET | `/models?dataset_id=` | Model list (tenant-filtered) |
| GET | `/tasks` | Available tasks |

## Charts

| Method | Path | Description |
|---|---|---|
| POST | `/charts/build` | `{chart_type, config, name, dataset_id?}` |
| GET | `/charts/recommend?dataset_id=` | Suggest charts |
| GET | `/charts/schema?dataset_id=` | Chart-compatible schema |
| GET | `/charts/saved` | Saved charts |

## Reports

| Method | Path | Description |
|---|---|---|
| POST | `/reports` | Create report |
| GET | `/reports/{id}` | |
| PATCH | `/reports/{id}` | Update |
| POST | `/reports/{id}/preview` | HTML preview |
| POST | `/reports/{id}/export` | Export (html/pdf/markdown/docx) |
| DELETE | `/reports/{id}` | Delete |

## Export

| Method | Path | Description |
|---|---|---|
| POST | `/export` | `{format: csv|tsv|json|xlsx|parquet|html, dataset_id?|sql?, project_id?, limit?}` |
| GET | `/export/download/{fname}` | Download export (authenticated) |

## Jobs (`/jobs*`)

| Method | Path | Description |
|---|---|---|
| GET | `/jobs` | Own jobs (limit 100, newest first) |
| GET | `/jobs/{job_id}` | Job detail: status, progress, error, retries, timestamps |

## Health & search

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/live` | Liveness (API) |
| GET | `/ready` | Readiness (DB + storage + cache) |
| GET | `/search?q=` | Global search (projects, datasets, columns, ...) |

## Error contract

All errors return:

```json
{
  "message": "Human-readable message",
  "error_id": "12-char correlation id",
  "code": "machine-readable code (e.g. unauthorized, not_found, validation_error, csrf_required, sql_safety_violation)",
  "detail": { "optional": "context" }
}
```

Headers: `X-Request-ID`, `X-Duration-Ms`, `X-RateLimit-*` (when enabled).

## Compatibility

- All API routes live under `/api/v1/...`.
- `POST /api/auth/login|register` still return `{access_token, ...}` in the body for API clients, but browser sessions now use HttpOnly cookies (the token is *also* in the response for backward compatibility).
