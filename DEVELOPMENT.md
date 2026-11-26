# Development

## Setup

```bash
# Backend (Python 3.14+):
cd backend
python -m venv .venv && source .venv/bin/activate   # or use system python
pip install -r requirements.txt

# Frontend:
cd frontend
npm install
```

## Running

Backend (dev): `python main.py` or `uvicorn main:app --host 0.0.0.0 --port 8000`
Worker (separate process): `python -m app.workers.worker_runner --poll 2.0`
Frontend (dev): `npm run dev` → http://localhost:5173 (proxies /api to http://127.0.0.1:8000).

Environment: the backend reads `backend/.env` (create it, or export environment variables). Required local values: `SECRET_KEY`, `JWT_SECRET`, `DATABASE_URL` (defaults to `sqlite:///backend/nexus.db`), `STORAGE_PATH`, `CACHE_PATH`, `EXPORT_PATH`.

## Tests

```bash
cd backend
python -m pytest tests/ -q          # full suite (~100 tests, ~25s)
python -m pytest tests/test_stats.py -q   # a single module
```

Test configuration (`backend/tests/conftest.py`):
- Uses a throwaway SQLite DB + temp dirs (`nexus_test.db` in a temp dir), generated dev secrets.
- `ENV=test`, `CSRF_ENABLED=true`, `WORKER_INLINE=true`.
- User data in `backend/nexus.db` is never touched (dev DB is ignored by tests).

## Code style

- Python 3.14, type annotations (`from __future__ import annotations`), f-strings, `logging` with structured context.
- Frontend: TypeScript strict, Tailwind CSS.

## Adding a feature

1. Update the relevant module; keep changes scoped (no unnecessary abstraction).
2. Add tests under `backend/tests/`.
3. Update docs: API (`API_DOCUMENTATION.md`), Database (`DATABASE_SCHEMA.md`), Data engine, Statistics (`STATISTICAL_METHODS.md`), Remaining work (`docs/REMAINING_WORK.md`), Changelog (`CHANGELOG.md`).
4. Run the test suite; all must pass.
5. Open a PR; ensure CI (TBD) runs tests + frontend build.

## Environment variables (dev)

| Variable | Default | Notes |
|---|---|---|
| `DATABASE_URL` | `sqlite:///<repo>/backend/nexus.db` | PostgreSQL in Docker |
| `SECRET_KEY` / `JWT_SECRET` | auto-generated (dev) | Strong values required in production |
| `COOKIE_NAME` | `nexus_token` | |
| `CSRF_COOKIE_NAME` | `nexus_csrf` | |
| `COOKIE_SECURE` | `false` | Set true in production |
| `COOKIE_SAMESITE` | `lax` | `lax`/`strict`/`none` |
| `CSRF_ENABLED` | `true` | |
| `WORKER_INLINE` | `true` (dev) | `false` + worker process in production |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | |
| `MAX_UPLOAD_MB` | 200 | |
| `RATE_LIMIT_ENABLED`/`MAX`/`WINDOW` | true/200/60 | |
