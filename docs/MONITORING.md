# Monitoring (minimum reliable)

No excessive logging. **No secrets, tokens, passwords, private dataset contents, or sensitive uploads
in logs** (`app/core/logging.py`, safe errors; `_minimal_env`; request logs exclude bodies).

## Application

- `GET /health` liveness, `GET /ready` readiness (DB `SELECT 1` + `STORAGE_PATH` + `CACHE_PATH`, 503
  when not ready), `GET /live`, `GET /metrics` (Prometheus text: `nexus_up`,`nexus_db_up`,
  `nexus_jobs_queued/running/failed/timed_out`,`nexus_requests_total`; **no secrets/data**).
- Docker `HEALTHCHECK` + `restart: unless-stopped` + `docker compose ps`.
- Structured **JSON logs** `ts,level,logger,msg,request_id,user_id,operation,duration_ms,status,exc`;
  `X-Request-ID`. **Log rotation** (Docker `json-file` `max-size`/`max-file`, or `logrotate`).
- `app.core.jobs` failed/timed-out → `list_failed_jobs`, `GET /jobs`, worker logs; `nexus_jobs_failed`.

## Infrastructure

CPU, RAM, disk, container status, storage usage — via `docker stats`, host metrics, `df`, `du`.
Watch `backend_storage`, `postgres_data`, `caddy_data`. Disk-pressure → `/ready` 503 on storage check.
DB health `pg_isready` / `nexus_db_up`. 

## Recommended (operator, minimal)

Scrape `/metrics` (Prometheus) → alert on `nexus_up==0`, `nexus_db_up==0`, `nexus_jobs_failed`,
`nexus_jobs_timed_out`, disk>80%, `5xx`. JSON logs → any sink. No PII. 
