# Troubleshooting

## Common issues

### 401 on all endpoints
- Check the auth cookie: log in via the UI or `curl -c cookies.txt -X POST /api/v1/auth/login`.
- `401` after logout is expected — the token is revoked server-side.
- Expired tokens: re-login. Access tokens last `ACCESS_TOKEN_EXPIRE_MINUTES` (default 10080 = 7 days).

### 422 on uploads
- Extension not allowed → convert to CSV/XLSX/JSON/Parquet or add the extension (update `SAFE_EXTENSIONS` in `app/services/datastore.py`).
- "Unsupported file type" also fires for `.xls` when `xlrd` is missing — install `xlrd>=2.0`.

### 500 on dataset preview / upload
- "Out of range float values are not JSON compliant" — the preview returns NaN (starlette rejects NaN). Fixed via `_jsonable` in `app/api/endpoints/datasets.py`.
- If you see this elsewhere (charts, profile JSON), convert values to `None` before returning.

### SQL returns 422/400
- "Only read-only analytical queries are allowed" — write statements are blocked by design.
- Common gotchas: `INSERT/UPDATE/DELETE` keywords anywhere (even in string literals that look like data) are rejected.
- Use `SELECT * FROM <table_id>` where `<table_id>` is the dataset ID or name; include the dataset in the request.

### Tests fail
```bash
cd backend
python -m pytest tests/ -q            # see failures
```
- Tests use a throwaway SQLite DB and temp dirs; `backend/nexus.db` is never modified by tests.
- If a test fails with "no such table", run `init_db()` — it is called by the autouse fixture.

### Dev server uses the wrong DB
- The backend reads `backend/.env` or environment variables. `DATABASE_URL` defaults to `sqlite:///<repo>/backend/nexus.db`.

### Docker: `unhealthy` on the backend
```bash
docker compose ps; docker compose logs backend
curl -f http://localhost:8000/ready
```
- Missing `SECRET_KEY`/`JWT_SECRET`/`CORS_ORIGINS` → container exits (validation error). Set them in `.env` (dev) or `.env.production.example` (prod).
- Postgres `unhealthy` → `docker compose logs db`; check `POSTGRES_PASSWORD`.

### Worker not processing jobs
- Verify jobs table: `curl http://localhost:8000/api/v1/jobs`.
- `WORKER_INLINE=false` in dev → jobs need the worker process (`docker compose up worker` or `python -m app.workers.worker_runner`).
- Restart-recovery: `recover_abandoned_jobs` requeues jobs whose worker died.

### Port conflicts
- 8000 (API), 5173 (frontend), 5432 (Postgres) — adjust via env or `docker compose -p`.

### Performance
- Upload 10k rows ≈ 0.4 s; 50k ≈ 1.2 s; 200k ≈ 4.7 s (measured, see [docs/REMAINING_WORK.md](docs/REMAINING_WORK.md)).
- Profile is the heaviest op (~10 ms/1k rows). Use `refresh=false` caching.

### Secrets/git
- `.env` is ignored and untracked; set `COOKIE_SECURE=true` in production.

## Reporting

Open issues with:
1. Reproduction steps (API call, endpoint).
2. Expected vs actual behavior.
3. Log excerpt (`X-Request-ID` from response headers).

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for self-help steps.
