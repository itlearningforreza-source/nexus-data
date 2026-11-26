"""Econometrics validation: OLS cross-checked against statsmodels; DAG analysis; 2SLS smoke."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

from app.services import stats as stats_service
from app.services.causal_inference import CausalInferenceEngine


def _synthetic_ols_df(n: int = 120) -> tuple[pd.DataFrame, np.ndarray]:
    rng = np.random.default_rng(101)
    x1 = rng.normal(0, 1, n)
    x2 = rng.normal(0, 1, n)
    y = 1.5 + 2.0 * x1 - 0.5 * x2 + rng.normal(0, 0.2, n)
    return pd.DataFrame({"y": y, "x1": x1, "x2": x2}), y


def test_ols_matches_statsmodels():
    df, y = _synthetic_ols_df()
    res = stats_service.linear_regression(df, "y", ["x1", "x2"])

    X = sm.add_constant(df[["x1", "x2"]])
    sm_res = sm.OLS(y, X).fit()

    # stats.py rounds R² to 4 decimals; coefficients to 6 decimals.
    assert res["r_squared"] == pytest.approx(sm_res.rsquared, abs=1e-3)
    coefs = {c["feature"]: c["coefficient"] for c in res["coefficients"]}
    assert coefs["x1"] == pytest.approx(sm_res.params["x1"], abs=1e-5)
    assert coefs["x2"] == pytest.approx(sm_res.params["x2"], abs=1e-5)
    assert coefs["intercept"] == pytest.approx(sm_res.params["const"], abs=1e-5)


def test_ols_residual_diagnostics():
    df, _ = _synthetic_ols_df()
    res = stats_service.linear_regression(df, "y", ["x1", "x2"])
    assert res["observations"] == 120
    assert res["coefficients"][0]["feature"] == "intercept"
    assert res["equation"].startswith("y =")


def test_dag_cycle_detection():
    engine = CausalInferenceEngine()
    dag = engine.create_dag([("a", "b"), ("b", "c")], nodes=["a", "b", "c"])
    assert dag["is_dag"] is True
    assert dag["nodes"] == ["a", "b", "c"]

    dag_cycle = engine.create_dag([("a", "b"), ("b", "a")])
    assert dag_cycle["is_dag"] is False


def test_dag_topological_order():
    engine = CausalInferenceEngine()
    dag = engine.create_dag([("a", "b"), ("b", "c"), ("a", "c")])
    order = dag["topological_order"]
    assert order is not None
    idx = {n: i for i, n in enumerate(order)}
    assert idx["a"] < idx["b"] < idx["c"]


def test_iv_2sls_smoke():
    """2SLS on synthetic data where treatment has a strong instrument."""
    rng = np.random.default_rng(202)
    n = 500
    z = rng.normal(0, 1, n)
    noise = rng.normal(0, 0.1, n)
    t = 0.7 * z + noise  # endogenous-ish treatment
    y = 1.0 + 0.5 * t + noise

    df = pd.DataFrame({"y": y, "t": t, "z": z})
    engine = CausalInferenceEngine()
    res = engine.iv_2sls(df, outcome="y", treatment="t", instruments=["z"])

    assert np.isfinite(res.effect)
    assert res.outcome == "y" and res.treatment == "t"
    assert isinstance(res.assumptions, dict)
    assert isinstance(res.diagnostics, dict)
