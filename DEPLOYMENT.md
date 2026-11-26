# Deployment

## Development (docker-compose.yml)

```bash
cp .env.example .env          # strong secrets required for dev too
docker compose up --build
```
- Postgres on 127.0.0.1:5432; backend on 127.0.0.1:8000; frontend on 127.0.0.1:5173.
- `WORKER_INLINE=true`: API runs jobs in-process; worker service runs too.

## Production (docker-compose.prod.yml)

```bash
cp .env.production.example .env
docker compose -f docker-compose.prod.yml up --build
```

Configuration contract:
- `SECRET_KEY`, `JWT_SECRET`, `CSRF_SECRET`: required, strong random values.
- `CORS_ORIGINS`: explicit allowlist; wildcard rejected in production.
- `DATABASE_URL`: `postgresql://user:pass@db:5432/nexus_data`.
- `ENV=production`, `DEBUG=false`, `WORKER_INLINE=false` (jobs via separate worker).
- `POSTGRES_PASSWORD`: required for the DB service.

Verification:

```bash
docker compose -f docker-compose.prod.yml ps
curl -f http://localhost:8000/ready
curl -f http://localhost:5173
```

## Health checks

| Endpoint | Purpose |
|---|---|
| `/health` | Liveness (process up) |
| `/live` | Liveness (API) |
| `/ready` | Readiness: DB connectivity + storage + cache dirs (503 when not ready) |

Container-level health checks: backend (`/health`), frontend (`/`), Postgres (`pg_isready`).

## Migrations

```bash
cd backend && alembic upgrade head
```
Run before deploying production. `002_jobs_lifecycle` is idempotent. `Base.metadata.create_all` runs automatically in dev.

## Backups & restore

- PostgreSQL data: volume `postgres_data` (`docker-compose.prod.yml`). Restore procedure:
  1. Stop all services: `docker compose -f docker-compose.prod.yml down`.
  2. Restore `postgres_data` volume from backup.
  3. `docker compose -f docker-compose.prod.yml up --build`.
- Export backups (CSV/PDF) in `exports/` (not automatic).
- Worker recovery: on start, `recover_abandoned_jobs` requeues RUNNING jobs whose worker is presumed dead.

## Rolling update & rollback

- Deploy new image, wait for readiness, then scale down old replicas.
- Rollback: redeploy previous image tag; DB is backward-compatible (002 only adds columns; `downgrade()` provided).
- Persistent volumes are never deleted by ordinary deployment.

## Graceful shutdown

- Backend: SIGTERM/SIGINT handled; in-flight requests drain (uvicorn).
- Worker: SIGTERM → `_shutdown` flag → poll loop exits, jobs released/completed.

## Logs & monitoring

- Structured JSON logs to stdout (JSON formatter).
- Log format: `{ts, level, logger, msg, request_id?, user_id?, operation?, duration_ms?, status?}`.
- Note: internal error details (exception messages) are logged server-side only; client responses are sanitized.
