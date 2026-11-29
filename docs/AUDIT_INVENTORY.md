# Repository Audit Inventory (evidence-based; not invented)

Stack (verified): **FastAPI + SQLAlchemy 2 + Pydantic v2** backend (Python 3.14 local; image
`python:3.11-slim-bookworm`); **pandas/numpy/SciPy/statsmodels/linearmodels/scikit-learn**;
**DuckDB** read-only SQL; **Polars** (execution engine, not wired to API); **Parquet** canonical
storage; **SQLite (dev) / PostgreSQL (prod)**; **Alembic** (001→002); **React 18 + Vite + TS +
Tailwind + React Query + zustand + react-router** frontend; **nginx** prod frontend; **gunicorn +
uvicorn workers** prod; **Docker**. Optional: **Redis** rate limiting, **MLflow**, **AI LLM**
(OpenAI-compatible), restricted **notebook** subprocess. No Celery/RQ; custom DB job queue.

Core flow **IMPORT→PROFILE→PREPARE→ANALYZE→VISUALIZE→EXPLAIN→EXPORT→REPRODUCE** implemented & E2E-verified.

See `RELEASE_READINESS.md`, `docs/REMAINING_WORK.md`, `REMEDIATION_SUMMARY.md` (historical).
