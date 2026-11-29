# Privacy & Data Handling

> This document describes how the Nexus Data software handles data. **It is not a legal
> opinion and is not a claim of GDPR/ISO/SOC2 certification.** The operator of any deployment
> is the data controller responsible for compliance in its jurisdiction.

## What is stored

- **Account**: email, name, password hash (PBKDF2-SHA256, 210k iterations; never plaintext),
  `is_active`, `is_verified`, `avatar_color`, `last_login`, created/updated timestamps.
- **Projects**: name, description, `owner_id`, archived/favorite flags, timestamps.
- **Datasets**: metadata + a canonical **Parquet** copy of your uploaded data stored on disk
  (`STORAGE_PATH`), original filename (sanitized), source type, row/column counts, quality score,
  tags, `owner_id`, version history (`DatasetVersion`, prior Parquet snapshots retained).
- **Charts / dashboards / reports / notebooks / saved queries / analyses / ML model metadata**.
- **Audit logs** (`AuditLog`): user_id, action, resource, timestamp, small `detail`. Auth events logged.
- **Jobs**: task, payload (e.g. `dataset_id`), result/error, worker, timestamps; retained then
  `cleanup_stale_jobs` (24h default). No raw data in job payloads by default.
- **AI conversations/messages** if the AI Analyst is used. If `AI_API_KEY`/`AI_BASE_URL` is set,
  **computed facts only** (not raw rows) are sent to that third-party LLM provider; that provider's
  own privacy policy applies. Disable by leaving `AI_API_KEY` empty.

## What is NOT stored

- No payment card data (no billing in this release). No raw passwords. No secrets in logs.
- Telemetry/analytics: **none**. No third-party tracking.

## Where data lives

Local/self-hosted by default. SQLite (dev) or PostgreSQL (prod). Files on local disk / mounted
volumes. If you configure PostgreSQL/Redis/SMTP/LLM providers, data flows there per your config.
No data leaves the machine unless you configure a third-party service.

## Sharing

Single-user-per-project; **no sharing with other users** in this release. Tenant isolation enforced
server-side (a user cannot access another user's project/dataset/chart/dashboard/report/notebook/
job/export by ID). See `SECURITY.md`.

## Retention & deletion

- Uploaded datasets, versions, derived artifacts persist until deleted. Deleting a dataset removes
  its DB rows (cascade); canonical Parquet file removal is best-effort. Deleting a project cascades.
- `cleanup_stale_jobs` removes completed/failed/cancelled/timed-out jobs older than 24h (configurable).
- Export artifacts are stored per-user under `EXPORT_PATH/<user_id>/`; not auto-expired (operator
  should clean up). 
- **Account deletion is not implemented in this release.** Project/dataset deletion is.
- Backups: operator responsibility; see `docs/BACKUP_RESTORE.md`. Secrets should be rotated.

## Your rights

Depends on your jurisdiction and your role as operator. This software provides access control and
deletion of your own data; it does not by itself establish legal compliance.

## Contact

Operator's contact (see deployment `CONTACT_EMAIL` / project repo). No fabricated contact provided.
