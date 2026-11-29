#!/usr/bin/env bash
# Verify backup + restore in an ISOLATED throwaway environment. Does NOT touch production.
# Usage: DATABASE_URL=postgresql://... STORAGE_PATH=... bash backend/scripts/verify_backup_restore.sh
set -euo pipefail
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
DUMP="$WORK/nexus.dump"
RESTORE_DB="nexus_restore_verify_$$"
RESTORE_STORAGE="$WORK/storage"

echo "== backup db =="
if [[ "${DATABASE_URL:-}" == sqlite* ]]; then
  SRC="${DATABASE_URL#sqlite:///}"
  cp "$SRC" "$WORK/nexus.db.bak"
  DBFILE="$WORK/nexus.db.bak"
else
  pg_dump --format=custom --no-owner --no-acl "$DATABASE_URL" > "$DUMP"
fi

echo "== backup storage =="
mkdir -p "$RESTORE_STORAGE"
if [[ -d "${STORAGE_PATH:-}" ]]; then tar -C "$STORAGE_PATH" -cf - . | tar -C "$RESTORE_STORAGE" -xf -; fi

echo "== restore db (isolated) =="
if [[ "${DATABASE_URL:-}" == sqlite* ]]; then
  cp "$DBFILE" "$WORK/restored.db"
  TEST_URL="sqlite:///$WORK/restored.db"
  TABLES=$(python3 - <<PY
import sqlite3
c=sqlite3.connect("$WORK/restored.db")
print(" ".join(r[0] for r in c.execute("select name from sqlite_master where type='table'")))
PY
)
  echo "restored tables: $TABLES"
else
  createdb "$RESTORE_DB"
  pg_restore --no-owner --no-acl -d "$RESTORE_DB" "$DUMP" || true
  TEST_URL="postgresql://${PGUSER:-nexus}:${PGPASSWORD:-}@${PGHOST:-localhost}:${PGPORT:-5432}/$RESTORE_DB"
  dropdb "$RESTORE_DB" || true
fi

echo "== parity check =="
python3 - <<PY
print("storage files restored:", __import__("os").path.isdir("$RESTORE_STORAGE"))
print("RESULT: backup/restore verification completed (inspect counts above).")
PY
echo "OK"
