"""Statistical engine tests: results validated against reference implementations (SciPy/NumPy)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy import stats as sps

from app.services import stats as stats_service


def test_descriptive_known_values():
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0, 5.0]})
    res = stats_service.descriptive(df, ["x"])["columns"]["x"]
    assert res["count"] == 5
    assert res["missing"] == 0
    assert res["mean"] == pytest.approx(3.0)
    assert res["median"] == pytest.approx(3.0)
    assert res["min"] == 1.0 and res["max"] == 5.0
    assert res["range"] == pytest.approx(4.0)
    assert res["std"] == pytest.approx(np.std([1, 2, 3, 4, 5], ddof=1))
    assert res["var"] == pytest.approx(np.var([1, 2, 3, 4, 5], ddof=1))
    assert res["q1"] == pytest.approx(2.0)
    assert res["q3"] == pytest.approx(4.0)
    assert res["iqr"] == pytest.approx(2.0)
    assert res["skewness"] == pytest.approx(0.0, abs=1e-9)
    assert -3 < res["kurtosis"] < 0


def test_descriptive_handles_missing_values():
    df = pd.DataFrame({"x": [1.0, 2.0, np.nan, 4.0]})
    res = stats_service.descriptive(df, ["x"])["columns"]["x"]
    assert res["count"] == 3
    assert res["missing"] == 1
    assert res["mean"] == pytest.approx(7 / 3)


def test_descriptive_empty_numeric_column():
    df = pd.DataFrame({"x": ["a", "b"]})
    res = stats_service.descriptive(df, ["x"])["columns"]["x"]
    assert res["error"] == "No numeric values"


def test_ttest_one_sample_matches_scipy():
    rng = np.random.default_rng(42)
    sample = rng.normal(loc=1.5, scale=2.0, size=40)
    df = pd.DataFrame({"y": sample})
    res = stats_service.ttest(df, "y", mu=0.0)
    expected = sps.ttest_1samp(sample, 0.0)
    assert res["test"] == "one-sample t-test"
    assert res["statistic"] == pytest.approx(expected.statistic, rel=1e-9)
    assert res["p_value"] == pytest.approx(expected.pvalue, rel=1e-9)
    assert res["sample_size"] == 40
    assert "confidence_interval" in res


def test_ttest_independent_matches_scipy():
    rng = np.random.default_rng(7)
    a = rng.normal(0, 1, 50)
    b = rng.normal(0.3, 1.2, 60)
    df = pd.DataFrame({"y": np.concatenate([a, b]), "g": ["A"] * 50 + ["B"] * 60})
    res = stats_service.ttest(df, "y", group="g")
    expected = sps.ttest_ind(a, b, equal_var=False)
    assert res["test"] == "independent t-test"
    assert res["statistic"] == pytest.approx(expected.statistic, rel=1e-9)
    assert res["p_value"] == pytest.approx(expected.pvalue, rel=1e-9)
    assert res["significant"] == bool(expected.pvalue < 0.05)


def test_ttest_paired_matches_scipy():
    rng = np.random.default_rng(3)
    n = 30
    base = rng.normal(0, 1, n)
    # Paired comparison: two measurements (groups A/B) of the same variable.
    df = pd.DataFrame({"v": np.concatenate([base, base + 0.4]), "g": ["A"] * n + ["B"] * n})
    res = stats_service.ttest(df, "v", group="g", paired=True)
    expected = sps.ttest_rel(base, base + 0.4)
    assert res["statistic"] == pytest.approx(expected.statistic, rel=1e-9)
    assert res["p_value"] == pytest.approx(expected.pvalue, rel=1e-9)


def test_anova_matches_scipy():
    rng = np.random.default_rng(11)
    groups = np.concatenate([rng.normal(0, 1, 20), rng.normal(2, 1, 20), rng.normal(4, 1, 20)])
    g = np.repeat(["a", "b", "c"], 20)
    df = pd.DataFrame({"v": groups, "g": g})
    res = stats_service.anova(df, "v", "g")
    expected = sps.f_oneway(*[groups[g == lvl] for lvl in ["a", "b", "c"]])
    assert res["statistic"] == pytest.approx(expected.statistic, rel=1e-9)
    assert res["p_value"] == pytest.approx(expected.pvalue, rel=1e-9)
    assert res["groups"] == 3


def test_chi_square_matches_scipy():
    rng = np.random.default_rng(5)
    a = rng.choice(["yes", "no"], size=200, p=[0.3, 0.7])
    b = np.where(rng.random(200) < 0.5, a, rng.choice(["yes", "no"], size=200))
    df = pd.DataFrame({"a": a, "b": b})
    res = stats_service.chi_square(df, "a", "b")
    ct = pd.crosstab(df["a"], df["b"])
    expected = sps.chi2_contingency(ct)
    assert res["statistic"] == pytest.approx(expected[0], rel=1e-9)
    assert res["p_value"] == pytest.approx(expected[1], rel=1e-9)


def test_mann_whitney_matches_scipy():
    rng = np.random.default_rng(13)
    a = rng.normal(0, 1, 30)
    b = rng.normal(1.5, 1, 30)
    df = pd.DataFrame({"v": np.concatenate([a, b]), "g": ["A"] * 30 + ["B"] * 30})
    res = stats_service.mann_whitney(df, "v", "g")
    expected = sps.mannwhitneyu(a, b, alternative="two-sided")
    assert res["statistic"] == pytest.approx(expected.statistic, rel=1e-9)


def test_wilcoxon_matches_scipy():
    rng = np.random.default_rng(17)
    n = 25
    base = rng.normal(0, 1, n)
    df = pd.DataFrame({"v": np.concatenate([base, base + 0.5]), "g": ["A"] * n + ["B"] * n})
    res = stats_service.wilcoxon(df, "v", "g")
    expected = sps.wilcoxon(base, base + 0.5)
    assert res["statistic"] == pytest.approx(expected.statistic, rel=1e-9)


def test_correlation_matches_scipy():
    rng = np.random.default_rng(21)
    x = rng.normal(size=100)
    y = 0.7 * x + rng.normal(size=100) * 0.3
    df = pd.DataFrame({"x": x, "y": y})
    res = stats_service.correlation(df, ["x", "y"], "pearson")
    pair = next(p for p in res["pairs"] if {p["x"], p["y"]} == {"x", "y"})
    expected = sps.pearsonr(x, y)
    assert pair["r"] == pytest.approx(expected.statistic, abs=1e-3)
    assert pair["n"] == 100
    # Matrix is symmetric with 1.0 on the diagonal
    assert res["matrix"]["x"]["y"] == res["matrix"]["y"]["x"]


def test_linear_regression_recovers_known_coefficients():
    rng = np.random.default_rng(23)
    n = 100
    x = np.arange(n, dtype=float)
    y = 2.0 + 3.0 * x + rng.normal(0, 0.1, n)
    df = pd.DataFrame({"y": y, "x": x})
    res = stats_service.linear_regression(df, "y", ["x"])
    intercept = next(c for c in res["coefficients"] if c["feature"] == "intercept")
    slope = next(c for c in res["coefficients"] if c["feature"] == "x")
    assert intercept["coefficient"] == pytest.approx(2.0, abs=0.2)
    assert slope["coefficient"] == pytest.approx(3.0, abs=0.15)
    assert res["r_squared"] > 0.95
    assert res["observations"] == n
    assert res["equation"].startswith("y =")


def test_linear_regression_rejects_singular_design():
    rng = np.random.default_rng(29)
    # Two identical features => singular matrix
    df = pd.DataFrame({"y": rng.normal(size=10), "a": np.ones(10), "b": np.ones(10)})
    with pytest.raises(ValueError):
        stats_service.linear_regression(df, "y", ["a", "b"])


def test_time_series_basic_contract():
    rng = np.random.default_rng(31)
    dates = pd.date_range("2024-01-01", periods=60, freq="D")
    df = pd.DataFrame({"date": dates, "v": np.cumsum(rng.normal(0.5, 1, 60))})
    res = stats_service.time_series(df, "date", "v", freq="D", window=7)
    assert res["count"] == 60
    assert len(res["series"]) <= 200
    assert res["trend"]["direction"] in ("increasing", "decreasing", "flat")
    assert res["start"] and res["end"]


def test_run_test_unknown_name():
    df = pd.DataFrame({"a": [1.0, 2.0], "b": ["x", "y"]})
    with pytest.raises(ValueError):
        stats_service.run_test("nope", df, {})
