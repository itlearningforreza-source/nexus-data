# Remaining Work

Honest list of items not completed, with severity and dependency. Everything here is tracked; the mission's Phase 18 (docs) is done for the required files (README, ARCHITECTURE, SECURITY, DATABASE_SCHEMA, API_DOCUMENTATION, DATA_ENGINE, STATISTICAL_METHODS, TESTING, TROUBLESHOOTING, CHANGELOG, ROADMAP, CONTRIBUTING).

## Critical

- [ ] **Full econometrics/causal validation suite** (`tests/test_econometrics.py`): property-based tests for OLS against `statsmodels.OLS`, DiD staggered adoption, RDD validation, threats-to-validity docs per method.
- [ ] **ML evaluation extras**: confusion matrix/ROC-AUC/PR-AUC/learning-curve generation (functions implemented in `app/services/ml.py`? verify) — export to CSV/PNG.
- [ ] **AI Analyst**: cost monitoring, provider abstraction verification (OpenAI/Anthropic), prompt-injection tests, sensitive-data redaction tests, graceful fallback when AI unavailable.

## High

- [ ] **Frontend advanced modules polish** (StatsPanel/MLPanel/Spreadsheet UX): keyboard shortcuts, undo/redo (spreadsheet), saved-chart preview thumbnails.
- [ ] **Spreadsheet parity**: implement SUMIFS, XLOOKUP, FILTER, SORT, UNIQUE, SEQUENCE, DATE/YEAR/MONTH/DAY, TEXT/CONCAT/LEFT/RIGHT/MID/LEN/TRIM (listed in `docs/SPREADSHEET_LIMITS.md`).

## Medium

- [ ] **Quant finance hardening**: data leakage tests (alignment), backtest-vs-future disclaimers in UI, annualization consistency tests vs QuantLib (as available).
- [ ] **Econometrics docs**: threats-to-validity matrix per method (`docs/ECONOMETRICS.md` expanded).

## Low

- [ ] Password reset (email-based; currently change-password with current password).
- [ ] Organization/team RBAC UX (server-side checks exist; UI only shows own data).
- [ ] CI/CD pipeline (.github/workflows) — add tests + frontend build.
- [ ] Redis: optional distributed rate limiting/cache — dev fallback exists.

## Verification gaps (measure, then close)

- Performance numbers measured: upload 0.38s (10k) → 4.7s (200k); profile 0.25s → 3.6s; preview 0.03–0.08s; SQL ~20ms (2.5k rows). Document in `docs/PERFORMANCE.md` on release.
- Notebook output rendering coverage.

## Historical (fixed during remediation)

- Duplicate Job models, atomic claim bugs, CSRF, secrets, tenant leaks, Python 3.14 strictness issues — see [CHANGELOG.md](CHANGELOG.md) (2.0.0).
