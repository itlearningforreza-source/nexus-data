# Statistical Methods

Engine: `app/services/stats.py` — SciPy, NumPy, pandas.

Every result includes: sample size, method, assumptions, test statistic, degrees of freedom (where applicable), p-value, 95% confidence interval (where applicable), effect size (where applicable), and interpretation text. All results are machine-readable (`JSON`) plus human-readable `interpretation`.

> **Honesty note:** `significant: true` means the test's null hypothesis was rejected (p < 0.05). It does **not** mean the effect is important. "Practical importance" must be judged from the effect size and domain context.

## Descriptive

`descriptive(df, columns)` — per column: count, missing, mean, median, mode, std, var, min, max, range, q1/q3/iqr, percentiles (1–99), skewness, kurtosis.

## Tests

| Test | Implementation |
|---|---|
| one-sample t-test | `sps.ttest_1samp` (mu default 0) |
| independent two-sample | `sps.ttest_ind(a, b, equal_var=False)` — Welch |
| paired | `sps.ttest_rel(a, b)` — requires equal group sizes |
| ANOVA | `sps.f_oneway` — requires ≥2 groups with 2+ obs |
| Chi-square | `sps.chi2_contingency` — with observed/expected, dof, effect size |
| Mann-Whitney U | `sps.mannwhitneyu(two-sided)` |
| Wilcoxon | `sps.wilcoxon(a, b)` — requires equal sizes |
| Kruskal-Wallis | `sps.kruskal` |

Two-sample semantics: pass a value column + a grouping column with exactly 2 non-empty levels (`column`, `group` params).

Normality assumption (Shapiro–Wilk) is checked on samples ≤5000 and reported with guidance when violated.

## Correlation

`correlation(df, columns, method)` — Pearson, Spearman, Kendall via pandas `.corr()`; per-pair r, p, n, strength, significance; full matrix + sorted pair list.

## Regression

`linear_regression(df, target, features)` — OLS via `np.linalg.lstsq` + `np.linalg.inv` (singular design → `ValueError`). Returns: coefficients with standard errors, t-stats, p-values, CI, R², adjusted R², RMSE, MAE, MSE, dof, equation text, interpretation.

## Time series

`time_series(df, date_col, value_col, freq, window)` — resample (sum), rolling mean, linear trend, mean/CAGR growth, capped at 200 points.

## Validation status

Reference-validated against SciPy/NumPy in `tests/test_stats.py`:
- `test_descriptive_known_values` — mean/median/std/quantiles vs NumPy (tolerance 1e-9).
- `test_ttest_one_sample_matches_scipy` / `test_ttest_independent_matches_scipy` / `test_ttest_paired_matches_scipy` — statistic/p-value vs `scipy.stats.ttest_*`.
- `test_anova_matches_scipy`, `test_chi_square_matches_scipy`, `test_mann_whitney_matches_scipy`, `test_wilcoxon_matches_scipy`, `test_correlation_matches_scipy` (r vs `scipy.stats.pearsonr`).
- `test_linear_regression_recovers_known_coefficients` — known true coefficients (2, 3) recovered within tolerance.

## Econometrics & causal inference

See [docs/ECONOMETRICS.md](docs/ECONOMETRICS.md).

## Quantitative finance

See [docs/QUANT_FINANCE.md](docs/QUANT_FINANCE.md).
