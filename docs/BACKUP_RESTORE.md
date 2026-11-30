# Backup & Restore

Operator responsibility. **A backup procedure that has never been tested is not considered verified.**
We provide the procedure and a verification script; we have **not** automated scheduling in-app.

## What to back up

1. **Database**: SQLite file `nexus.db` **or** PostgreSQL dump (`pg_dump`). 
2. **Object/data volume**: `STORAGE_PATH` (canonical Parquet + `incoming/`). 
3. **Exports**: `EXPORT_PATH` (usually not critical; regenerable). 
4. **Secrets**: store separately, encrypted; **never** in the data backup. 

## Backup (PostgreSQL production)

```bash
pg_dump --format=custom --no-owner --no-acl "$DATABASE_URL" > nexus-$(date +%F).dump
tar -C "$STORAGE_PATH" -czf nexus-storage-$(date +%F).tar.gz .
```

SQLite: stop app, copy `nexus.db` + `nexus.db-wal` + `nexus.db-shm`, restart. Or `sqlite3 nexus.db ".backup ..."`.

## Restore (isolated test FIRST)

```bash
# Restore into a THROWAWAY database + temp storage; verify; do not restore over production.
createdb nexus_restore
pg_restore --no-owner --no-acl -d nexus_restore nexus-DATE.dump
mkdir /tmp/nexus_restore_storage && tar -C /tmp/nexus_restore_storage -xzf nexus-storage-DATE.tar.gz
```

## Verification (test restore in isolated env)

`backend/scripts/verify_backup_restore.sh` (provided). **VERIFIED on real PostgreSQL 18.6** — see `docs/BACKUP_RESTORE_VERIFIED.md`. Run in CI/cron.

## Rollback migrations

Alembic `alembic downgrade -1`. Irreversible migrations (data rewrites) require backup first.
`alembic upgrade head` on deploy; never `downgrade` on production without tested backup.

## Retention / RPO / RTO

Operator-set. Recommend daily DB + storage backups, retained 30 days, tested restore monthly. A real restore test has been executed on isolated PostgreSQL (see `docs/BACKUP_RESTORE_VERIFIED.md`); repeat in your environment.
