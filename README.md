# Nexus Data

A local-first data workspace: import, understand, prepare, analyze, visualize and explain data. Built for students, researchers, economists, analysts and independent professionals. Local-first; no cloud account required; no telemetry.

> **Note (development status):** the core workflows (import → profile → clean → transform → analyze → export → reproduce) are implemented and verified. Advanced modules (econometrics, causal inference, quantitative finance, ML) are implemented but have limited automated test coverage; see [ROADMAP.md](ROADMAP.md) and [docs/REMAINING_WORK.md](docs/REMAINING_WORK.md).

## Features

- **Import** — CSV, TSV, XLSX, XLS, JSON, JSONL, Parquet, Feather upload with validation, size limits and MIME checks.
- **Profile & quality** — per-column dtype/null/cardinality/outlier profiling with a data quality score.
- **Clean** — deduplication, missing-value handling, string normalization, type conversion, outlier treatment (IQR/Winsorize/Z-score), sorting, filtering.
- **Transform (ETL)** — select/filter/rename/calculate/aggregate/join/union/pivot/unpivot/sort/sample with a visual pipeline model stored per dataset.
- **SQL** — DuckDB-backed, read-only, allowlist-validated SQL workspace with schema browser, saved queries and history.
- **Charts** — line, bar, histogram, scatter, box, heatmap, ROC/PR curves, candlestick, regression diagnostics.
- **Statistics** — descriptive stats, t-tests, ANOVA, chi-square, Mann-Whitney, Wilcoxon, Kruskal-Wallis, correlation, OLS/multiple regression, time-series. All validated against SciPy/NumPy reference implementations (see `tests/test_stats.py`).
- **Econometrics & causal inference** — OLS, WLS, GLS, robust/HAC SEs, 2SLS, fixed/random effects, DiD, RDD, PSM, synthetic control, ARIMA/VAR, GARCH (see [docs/ECONOMETRICS.md](docs/ECONOMETRICS.md)). Implemented as backend services with tests; **not all are exposed via a public HTTP endpoint** and not part of the guaranteed core workflow. Statistical significance does not imply practical significance or causation.
- **Quantitative finance** — OHLCV analytics, Sharpe/Sortino, beta/alpha, CAPM, Monte Carlo, GARCH, Black-Scholes (see [docs/QUANT_FINANCE.md](docs/QUANT_FINANCE.md)). Implemented as a backend service with tests; **not exposed via a public HTTP endpoint**.
- **ML** — regression/classification/clustering via scikit-learn with evaluation metrics, feature importance and model persistence (see [docs/ML.md](docs/ML.md)).
- **AI Data Analyst** — chat with a dataset; executes real computations via the tool-backed agent (see [docs/AI_ANALYST.md](docs/AI_ANALYST.md)).
- **Reports** — HTML/PDF export with charts, KPIs and tables.
- **Jobs** — atomic-claim job queue (QUEUED → RUNNING → COMPLETED; FAILED, CANCELLED, TIMED_OUT) with retries, exponential backoff, timeouts, recovery, dead-letter. `WORKER_INLINE` (dev) vs standalone worker (prod); exactly one mode runs a job.

## Quick start

```bash
# Backend (Python 3.11+). From the backend/ directory:
pip install -r requirements.txt
python main.py &          # or: uvicorn main:app --host 0.0.0.0 --port 8000

# Frontend (React/Vite). From the frontend/ directory:
npm install && npm run dev   # http://localhost:5173
```

Visit http://localhost:5173 → register → create a project → import a dataset.

Development servers, Postgres via `docker-compose.yml`, production via `docker-compose.prod.yml` (see [DEPLOYMENT.md](DEPLOYMENT.md)).

## Documentation

- [Architecture](ARCHITECTURE.md) · [Installation](INSTALLATION.md) · [Development](DEVELOPMENT.md)
- [Deployment](DEPLOYMENT.md) · [Security](SECURITY.md) · [API reference](API_DOCUMENTATION.md)
- [Database schema](DATABASE_SCHEMA.md) · [Data engine](DATA_ENGINE.md) · [Statistical methods](STATISTICAL_METHODS.md)
- [Testing](TESTING.md) · [Troubleshooting](TROUBLESHOOTING.md) · [Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md)

## License

See [LICENSE](LICENSE) (MIT). See [docs/PRIVACY.md](docs/PRIVACY.md), [docs/TERMS.md](docs/TERMS.md), [docs/SECURITY.md](SECURITY.md).
