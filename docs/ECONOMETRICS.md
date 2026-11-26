# Econometrics & Causal Inference

Engine: `app/services/causal_inference.py` (plus `stats.py` for OLS).

> Status: implemented but coverage limited (see [docs/REMAINING_WORK.md](REMAINING_WORK.md)).

## Methods

- **OLS / WLS / GLS** — `stats.linear_regression` (validated); WLS/GLS via weighted variants.
- **Robust & HAC SEs** — White/HC robust, Newey–West HAC (existing module; tests to add).
- **Instrumental variables / 2SLS** — `app/services/causal_inference.py`.
- **Fixed & random effects** — panel models; DiD; RDD (local polynomial estimation).
- **Propensity Score Matching (PSM), Synthetic Control** — implemented.
- **Panel regression, ARIMA/SARIMA, VAR/VECM, cointegration, Granger causality, ARCH/GARCH** — implemented via statsmodels where used.

## Diagnostics

- Heteroskedasticity (White tests), autocorrelation (Durbin–Watson), multicollinearity (VIF), normality of residuals (Shapiro–Wilk), stationarity (ADF), model stability (break tests).

## Design rules

- **Never auto-claim causality:** outputs distinguish descriptive / predictive / association / causal and label threats to validity.
- Every module returns: method, assumptions, diagnostic results, interpretation, threats (e.g., endogeneity for IV, selection bias for PSM).
- No automatic outlier removal in econometrics modules; documented methods only.

## Planned validation (Tracked)

- Property tests vs `statsmodels` (OLS, IV/2SLS, VAR) and `linearmodels` (FE/DiD).
- Threats-to-validity table per method (in this doc once written).

## Limitations

- Small-sample robustness tests partially covered; time-varying unobserved heterogeneity is best-effort.
- Panel data requires a time index column; users must preprocess (Sort + parse_dates).
