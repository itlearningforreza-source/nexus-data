# Data Retention & Deletion Policy

Defaults in this release; operator-configurable. Honest about what is NOT automated.

## Retention

- **Account/project/dataset**: retained until user deletes; no automatic expiry.
- **Dataset versions**: every clean/transform creates a new canonical Parquet snapshot + DB row;
  retained until dataset deleted. `restore/{version}` copies an old snapshot forward.
- **Exports**: per-user `EXPORT_PATH/<user_id>/`; **not auto-expired**; operator cleanup.
- **Jobs**: `cleanup_stale_jobs(max_age_hours=24)` deletes COMPLETED/FAILED/CANCELLED/TIMED_OUT;
  run by worker periodically / `task=cleanup`. Failed jobs retained for dead-letter until cleanup.
- **Audit logs**: retained; no automatic purge.
- **Notebook outputs**: stored in DB JSON; cleared with notebook.
- **Temp files**: notebook sandbox temp dirs removed; upload temp removed on parse failure;
  cache (`CACHE_PATH`) profile cache invalidated on new version.

## Deletion

- `DELETE /datasets/{id}`: removes dataset + `DatasetColumn`/`DatasetVersion` rows (cascade).
  Canonical Parquet removal best-effort. Project delete cascades datasets/charts/... 
- `DELETE /projects/{id}`: cascade. `DELETE /charts`, `/dashboards`, `/reports`, `/notebooks`.
- **Account deletion: NOT IMPLEMENTED.** 
- `restore`/backups: deleted-from-app data may persist in backups; operator policy applies.

## Safe deletion

No hard-delete of user data by default on deploy; `docker volume` persistent; migrations not
destructive. See `docs/BACKUP_RESTORE.md`.
