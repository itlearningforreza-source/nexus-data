# Installation

## Prerequisites

- Python 3.14+ (backend) — `pip install -r backend/requirements.txt`
- Node.js 18+ (frontend) — `npm install` in `frontend/`
- Docker (optional; for dev/prod stacks)

Optional system deps (Windows/other): none required; PyArrow/pandas wheels are pure Python.

## Backend install (local dev)

```bash
cd backend
pip install -r requirements.txt
# (optional) create backend/.env — see DEVELOPMENT.md
python main.py                       # uvicorn dev server on :8000
```

## Frontend install (local dev)

```bash
cd frontend
npm install
npm run dev                          # http://localhost:5173
```

Dev flow: run backend + frontend; `vite` proxies `/api` → `http://127.0.0.1:8000`.

## First run

1. Open http://localhost:5173 → register an account (local dev).
2. Create a project → upload a dataset (CSV etc.).
3. Verify health endpoints: `curl http://localhost:8000/health`.

## Production install

1. `cp .env.production.example .env` — fill in `SECRET_KEY`, `JWT_SECRET`, `CORS_ORIGINS`, `POSTGRES_PASSWORD`.
2. `docker compose -f docker-compose.prod.yml up --build`.
3. Run migrations first: `cd backend && alembic upgrade head`.

## Environment variables

See [DEVELOPMENT.md](DEVELOPMENT.md) (env table) and [SECURITY.md](SECURITY.md).

## Verify the installation

```bash
curl -s http://localhost:8000/health
curl -s http://localhost:8000/ready
curl -s http://localhost:8000/live
```

## Troubleshooting

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
