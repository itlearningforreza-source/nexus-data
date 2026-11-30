# Supported Deployment Topology (beta)

**Single backend worker is the supported topology.** 

## Required

- **Exactly one backend API worker process.** The production image runs `gunicorn ... --workers 1`.
  Do **not** set `--workers N>1`.
- **Either `WORKER_INLINE=true`** (single process runs jobs) **or `WORKER_INLINE=false` + exactly
  one standalone `app.workers.worker_runner` worker process.** Job claiming is DB-atomic and safe
  across processes, but state below is not.

## Why single-worker

These are **in-process, not shared**:

| State | Store | Multi-worker consequence |
|---|---|---|
| Revoked token set (`_revoked_tokens`) | `set` in memory | Logout revocation not propagated; revoked token valid on another worker. |
| Spreadsheet workbooks (`_workbooks`) | dict in memory | Workbook not found on another worker; lost on restart. (In any case not persisted.) |
| Rate-limit sliding window (`_rate_limit_storage`) | per-process deque | Per-worker limits; N× effective limit. |
| (Production) Redis rate limiting | Redis when `REDIS_URL` + `ENV=production` | Only if configured; **not** used for revocation/workbook. |
| CSRF per-process secret | in memory when `CSRF_SECRET` unset | **Set `CSRF_SECRET`.** |
| Dev generated `SECRET_KEY`/`JWT_SECRET` | in memory | Sessions invalid across workers/restarts. **Set both.** |
| MLflow | lazy; file/DB store | Not shared. |
| Notebook temp | per-call tempdir | Fine. |

## Jobs

`Job` in DB. `claim_next_job` atomic (`UPDATE...RETURNING` / `FOR UPDATE SKIP LOCKED`); no duplicate
execution. `WORKER_INLINE=false` + one worker safe. Recovery `recover_abandoned_jobs`, timeouts,
`enforce_job_timeouts`. **Not** horizontal-scaling-verified for API state above.

## Horizontal scaling (NOT claimed)

Requires: shared session/revocation store (e.g. Redis/DB), persisted workbook, distributed rate
limit (Redis provided for rate limit only), shared `CSRF_SECRET`, shared `SECRET_KEY`/`JWT_SECRET`,
**and tests**. Not implemented/verified. 

## Restart

DB + storage persistent volumes; in-memory state lost on restart (revocation cleared, workbooks
lost, rate limits reset). `recover_abandoned_jobs` requeues running jobs on startup. 
