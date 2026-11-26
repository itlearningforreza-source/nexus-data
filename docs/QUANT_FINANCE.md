# Quantitative Finance

Engine: `app/services/quant_finance.py` (and `stats.py` for returns).

> Status: implemented but coverage limited (see [docs/REMAINING_WORK.md](REMAINING_WORK.md)).

## Supported

- **OHLCV data** — load + normalize timestamps (UTC).
- **Returns** — simple returns (and log returns).
- **Volatility** — EWMA/GARCH (module; tests pending).
- **Drawdown** — max drawdown series, recovery, tail events.
- **Risk metrics** — Sharpe, Sortino, beta, alpha (CAPM), VaR (parametric/historical), Expected Shortfall.
- **Portfolio** — correlation/covariance matrices, simple optimizers (max return / min risk), weights validation.
- **Stress testing** — scenario shifts on returns/correlations.
- **Monte Carlo** — Geometric Brownian Motion simulation + Black-Scholes pricing.

## Design rules

- **No look-ahead/survivorship bias:** all metrics computed on the given series; module does not synthesize missing trading days (user responsibility — document in module).
- **Annotation:** every output includes data source/assumptions/period conventions (e.g., annualization factors).
- **No backtest-as-fact:** reports label historical performance as historical, not as guaranteed future performance.

## Planned validation (Tracked)

- Property tests vs `QuantLib`/`yfinance`-style reference where feasible (e.g., returns, VaR).
- Alignment tests (index normalization).

## Limitations

- Historical volatility smoothing parameterized; not configurable yet.
- Transaction costs are excluded by default; stress scenarios limited to simple parameter shifts.
