"""ML service smoke tests: run_ml on synthetic data, task inference, metrics."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.services import ml as ml_service
from app.core.errors import ValidationError


def _synthetic_regression_df(n: int = 200) -> pd.DataFrame:
    rng = np.random.default_rng(303)
    x = np.arange(n, dtype=float)
    y = 3.0 + 2.0 * x + rng.normal(0, 0.5, n)
    return pd.DataFrame({"x": x, "y": y})


def _synthetic_classification_df(n: int = 200) -> pd.DataFrame:
    rng = np.random.default_rng(304)
    x = rng.normal(0, 1, n)
    p = 1 / (1 + np.exp(-(x - 0.5)))
    y = (rng.random(n) < p).astype(int)
    return pd.DataFrame({"x": x, "y": y})


def test_run_ml_regression_returns_metrics():
    df = _synthetic_regression_df()
    result = ml_service.run_ml(df, target="y", features=["x"], task="regression", random_state=42)
    assert result["task"] == "regression"
    assert result["models"]  # at least one model trained
    assert result["best_metrics"]
    # Metrics from the default algorithm should include an R²-like or MSE metric
    metrics = result["best_metrics"]
    assert any("r2" in k or "mse" in k or "mae" in k for k in metrics)


def test_run_ml_classification_task_inference():
    df = _synthetic_classification_df()
    result = ml_service.run_ml(df, target="y", features=["x"], random_state=42)
    assert result["task"] == "classification"


def test_run_ml_rejects_missing_target():
    df = _synthetic_regression_df()
    with pytest.raises(ValidationError):
        ml_service.run_ml(df, target="nope", features=["x"])


def test_run_ml_rejects_no_features():
    df = _synthetic_regression_df()
    with pytest.raises(ValidationError):
        ml_service.run_ml(df, target="y", features=[])
