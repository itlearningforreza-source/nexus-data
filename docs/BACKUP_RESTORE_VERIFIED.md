# Backup & Restore — VERIFIED RESULTS (PostgreSQL)

Executed on an **isolated, throwaway PostgreSQL 18.6 instance** (initdb in `/tmp`, separate port,
socket; **not** production). Real `pg_dump`/`pg_restore`/`psql`. Not fabricated.

## Environment

- PostgreSQL 18.6, `pg_dump`/`pg_restore` 18.6, isolated cluster, separate source/dst databases.
- `alembic upgrade head` on clean `nexus_restore_src` → `001_initial`→`002_jobs_lifecycle` **PASS**
  (**and this caught + fixed a real defect**: `001_initial` created `organization_users` referencing
  `users` before `users` existed → `UndefinedTable` on PostgreSQL; **reordered**. SQLite didn't catch it.)

## Procedure executed (realistic data)

1. `alembic upgrade head` (clean DB). 2. Insert **users(2), projects(2), datasets(1), jobs(1)** with
   relationships (`owner_id`, `project_id`, `dataset→project→owner`). 3. `pg_dump -Fc --no-owner
   --no-acl`. 4. `pg_restore --list` integrity. 5. `createdb` separate `nexus_restore_dst`; 
   `pg_restore --no-owner --no-acl`. 6. Parity `count(*)`. 7. Relationship check. 8. **App on restored**
   (SQLAlchemy `SELECT count`, `alembic_version`). 9. Corrupted backup. 10. Missing backup. 11. Truncated
   (interrupted) backup. 12. Interrupted `pg_dump` (killed → 0 bytes). 

## Results (actual output)

| Check | Result |
|---|---|
| `alembic upgrade head` clean PostgreSQL | **PASS** (`002_jobs_lifecycle`) |
| dump size | 128332 bytes; `pg_restore --list` **OK** |
| source counts | users=2 projects=2 datasets=1 jobs=1 |
| **restored counts** | users=2 projects=2 datasets=1 jobs=1 (**parity**) |
| relationship `datasets→projects.owner_id=datasets.owner_id` | **1** (intact) |
| **app can query restored** | **OK**; `alembic_version=002_jobs_lifecycle` |
| **corrupted backup** | **rejected** (non-zero; `pg_restore` error; not silently used) |
| **missing backup** | `pg_restore: error: could not open input file` |
| **truncated/interrupted backup** | **rejected** (`end of file`; `--list` fails) |
| **interrupted `pg_dump`** | 0-byte file; **not usable** |
| production data touched | **NO** (isolated temp cluster; dropped afterwards) |

## SQLite

Not re-tested on PostgreSQL here beyond above. SQLite: copy `nexus.db`+`-wal`+`-shm` while stopped, or
`sqlite3 nexus.db ".backup ..."`. **Not claimed for production; PostgreSQL recommended.**

## Verified backup procedure

`docs/BACKUP_RESTORE.md` + `backend/scripts/verify_backup_restore.sh`. For PostgreSQL, the above
manual sequence is what was run. Re-run in CI/cron. Recovery = restore into clean DB + `alembic
upgrade head` + verify counts + smoke `/ready`. Rollback `alembic downgrade -1`.
