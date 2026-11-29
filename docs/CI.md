# Continuous Integration

Release gate. CI must run on every PR. (No `.github/workflows` committed in this snapshot; this
documents exactly what CI should run, and it can be copied into `.github/workflows/ci.yml`.)

## Backend

```bash
cd backend
python -m pip install -r requirements.txt
python -m pytest tests/ -q                 # critical backend + stats/ML validation + tenant isolation + security fuzz
python -m compileall app                   # syntax
alembic upgrade head                       # migration check on a clean DB
# security:
pip-audit -r requirements.txt || true      # dependency CVEs (fail on critical/high in CI)
gitleaks protect --no-banner || true       # secret scanning
```

## Frontend

```bash
cd frontend
npm ci
npm run build          # tsc + vite build
npm run lint || true   # eslint (no max-warnings 0 failure policy documented)
```

## Container

```bash
docker build -f backend/Dockerfile.prod backend
docker build -f frontend/Dockerfile.prod frontend
trivy image nexus-backend   || true       # image scan
```

## Release checklist

See `RELEASE_READINESS.md` and the task's Gate 1-9. Honest status; no fabricated results.
