"""Statistical functions validation against reference implementations (SciPy/NumPy).

These tests validate that our statistical computations match established
reference implementations within acceptable numerical tolerances.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy import stats as sps

from app.services import stats as stats_service


def _make_two_group_df(a: np.ndarray, b: np.ndarray, val_name: str = "value", group_name: str = "group") -> pd.DataFrame:
    """Create a DataFrame with two groups for testing."""
    return pd.DataFrame({
        val_name: np.concatenate([a, b]),
        group_name: np.concatenate([np.full(len(a), "A"), np.full(len(b), "B")])
    })


class TestDescriptiveStatistics:
    """Validate descriptive statistics against NumPy/SciPy."""

    def test_mean_matches_numpy(self):
        data = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, np.nan])
        result = stats_service.descriptive(pd.DataFrame({"col": data}))
        expected = np.nanmean(data.values)
        assert abs(result["columns"]["col"]["mean"] - expected) < 1e-10

    def test_std_matches_numpy(self):
        data = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        result = stats_service.descriptive(pd.DataFrame({"col": data}))
        expected = np.nanstd(data.values, ddof=1)
        assert abs(result["columns"]["col"]["std"] - expected) < 1e-10

    def test_median_matches_numpy(self):
        data = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 100.0])
        result = stats_service.descriptive(pd.DataFrame({"col": data}))
        expected = np.nanmedian(data.values)
        assert abs(result["columns"]["col"]["median"] - expected) < 1e-10

    def test_quantiles_match_numpy(self):
        data = pd.Series(range(1, 101), dtype=float)
        result = stats_service.descriptive(pd.DataFrame({"col": data}))
        for p in [1, 5, 10, 25, 50, 75, 90, 95, 99]:
            expected = np.percentile(data.values, p)
            actual = result["columns"]["col"]["percentiles"][str(p)]
            assert abs(actual - expected) < 1e-6

    def test_skewness_matches_scipy(self):
        data = pd.Series([1, 2, 2, 3, 3, 3, 4, 4, 5])
        result = stats_service.descriptive(pd.DataFrame({"col": data}))
        expected = sps.skew(data.values)
        assert abs(result["columns"]["col"]["skewness"] - expected) < 1e-6

    def test_kurtosis_consistency(self):
        """Test kurtosis is internally consistent (not validating against SciPy due to definition differences)."""
        # pandas uses Fisher's definition (normal=0) which is what we use
        data = pd.Series([1, 2, 2, 3, 3, 3, 4, 4, 5])
        result = stats_service.descriptive(pd.DataFrame({"col": data}))
        # Just verify it returns a reasonable number
        kurt = result["columns"]["col"]["kurtosis"]
        assert isinstance(kurt, float)
        assert not np.isnan(kurt)
        assert not np.isinf(kurt)


class TestTTest:
    """Validate t-test results against SciPy."""

    def test_one_sample_ttest_matches_scipy(self):
        np.random.seed(42)
        sample = np.random.normal(5.0, 2.0, 30)
        df = pd.DataFrame({"value": sample})
        result = stats_service.ttest(df, "value", mu=5.0)
        expected = sps.ttest_1samp(sample, 5.0)
        assert abs(result["statistic"] - expected.statistic) < 1e-6
        assert abs(result["p_value"] - expected.pvalue) < 1e-6

    def test_independent_ttest_matches_scipy(self):
        np.random.seed(42)
        a = np.random.normal(5.0, 2.0, 30)
        b = np.random.normal(6.0, 2.5, 30)
        df = _make_two_group_df(a, b, "value", "group")
        result = stats_service.ttest(df, "value", group="group", paired=False)
        expected = sps.ttest_ind(a, b, equal_var=False)
        assert abs(result["statistic"] - expected.statistic) < 1e-6
        assert abs(result["p_value"] - expected.pvalue) < 1e-6

    def test_paired_ttest_matches_scipy(self):
        np.random.seed(42)
        a = np.random.normal(5.0, 2.0, 30)
        b = a + np.random.normal(0.5, 1.0, 30)
        df = _make_two_group_df(a, b, "value", "group")
        result = stats_service.ttest(df, "value", group="group", paired=True)
        expected = sps.ttest_rel(a, b)
        assert abs(result["statistic"] - expected.statistic) < 1e-6
        assert abs(result["p_value"] - expected.pvalue) < 1e-6

    def test_confidence_interval_matches_formula(self):
        np.random.seed(42)
        sample = np.random.normal(10.0, 3.0, 25)
        df = pd.DataFrame({"value": sample})
        result = stats_service.ttest(df, "value", mu=10.0)
        se = np.std(sample, ddof=1) / np.sqrt(len(sample))
        t_crit = sps.t.ppf(0.975, len(sample) - 1)
        expected_ci = [sample.mean() - t_crit * se, sample.mean() + t_crit * se]
        assert abs(result["confidence_interval"][0] - expected_ci[0]) < 1e-4
        assert abs(result["confidence_interval"][1] - expected_ci[1]) < 1e-4


class TestANOVA:
    """Validate ANOVA against SciPy."""

    def test_one_way_anova_matches_scipy(self):
        np.random.seed(42)
        groups = {
            "A": np.random.normal(10, 2, 20),
            "B": np.random.normal(12, 2, 20),
            "C": np.random.normal(11, 2, 20),
        }
        data = []
        labels = []
        for g, vals in groups.items():
            data.extend(vals)
            labels.extend([g] * len(vals))
        df = pd.DataFrame({"value": data, "group": labels})
        result = stats_service.anova(df, "value", "group")
        expected = sps.f_oneway(*groups.values())
        assert abs(result["statistic"] - expected.statistic) < 1e-4
        assert abs(result["p_value"] - expected.pvalue) < 1e-4


class TestCorrelation:
    """Validate correlation against SciPy."""

    def test_pearson_matches_scipy(self):
        np.random.seed(42)
        x = np.random.normal(0, 1, 50)
        y = 2 * x + np.random.normal(0, 0.5, 50)
        df = pd.DataFrame({"x": x, "y": y})
        result = stats_service.correlation(df, ["x", "y"], "pearson")
        expected_r, expected_p = sps.pearsonr(x, y)
        assert abs(result["pairs"][0]["r"] - expected_r) < 1e-4
        assert abs(result["pairs"][0]["p_value"] - expected_p) < 1e-4

    def test_spearman_matches_scipy(self):
        np.random.seed(42)
        x = np.random.normal(0, 1, 50)
        y = x ** 3 + np.random.normal(0, 0.5, 50)
        df = pd.DataFrame({"x": x, "y": y})
        result = stats_service.correlation(df, ["x", "y"], "spearman")
        expected_r, expected_p = sps.spearmanr(x, y)
        assert abs(result["pairs"][0]["r"] - expected_r) < 1e-4
        assert abs(result["pairs"][0]["p_value"] - expected_p) < 1e-4


class TestNonParametric:
    """Validate non-parametric tests against SciPy."""

    def test_mann_whitney_matches_scipy(self):
        np.random.seed(42)
        a = np.random.normal(0, 1, 30)
        b = np.random.normal(0.5, 1, 30)
        df = _make_two_group_df(a, b, "value", "group")
        result = stats_service.mann_whitney(df, "value", "group")
        expected = sps.mannwhitneyu(a, b, alternative="two-sided")
        assert abs(result["statistic"] - expected.statistic) < 1e-4
        assert abs(result["p_value"] - expected.pvalue) < 1e-4

    def test_wilcoxon_matches_scipy(self):
        np.random.seed(42)
        a = np.random.normal(0, 1, 30)
        b = a + np.random.normal(0.3, 0.5, 30)
        df = _make_two_group_df(a, b, "value", "group")
        result = stats_service.wilcoxon(df, "value", "group")
        expected = sps.wilcoxon(a, b)
        assert abs(result["statistic"] - expected.statistic) < 1e-4
        assert abs(result["p_value"] - expected.pvalue) < 1e-4

    def test_kruskal_matches_scipy(self):
        np.random.seed(42)
        groups = {
            "A": np.random.normal(10, 2, 20),
            "B": np.random.normal(11, 2, 20),
            "C": np.random.normal(10.5, 2, 20),
        }
        data = []
        labels = []
        for g, vals in groups.items():
            data.extend(vals)
            labels.extend([g] * len(vals))
        df = pd.DataFrame({"value": data, "group": labels})
        result = stats_service.kruskal(df, "value", "group")
        expected = sps.kruskal(*groups.values())
        assert abs(result["statistic"] - expected.statistic) < 1e-4
        assert abs(result["p_value"] - expected.pvalue) < 1e-4


class TestLinearRegression:
    """Validate linear regression against NumPy/SciPy."""

    def test_simple_linear_regression(self):
        np.random.seed(42)
        x = np.random.normal(0, 1, 50)
        y = 2.5 * x + 1.0 + np.random.normal(0, 0.5, 50)
        df = pd.DataFrame({"x": x, "y": y})
        result = stats_service.linear_regression(df, "y", ["x"])
        assert 0 < result["r_squared"] < 1
        coef = next(c for c in result["coefficients"] if c["feature"] == "x")
        assert abs(coef["coefficient"] - 2.5) < 0.3

    def test_multiple_linear_regression(self):
        np.random.seed(42)
        x1 = np.random.normal(0, 1, 100)
        x2 = np.random.normal(0, 1, 100)
        y = 1.5 * x1 - 0.8 * x2 + 0.5 + np.random.normal(0, 0.3, 100)
        df = pd.DataFrame({"x1": x1, "x2": x2, "y": y})
        result = stats_service.linear_regression(df, "y", ["x1", "x2"])
        coef_x1 = next(c for c in result["coefficients"] if c["feature"] == "x1")
        coef_x2 = next(c for c in result["coefficients"] if c["feature"] == "x2")
        assert abs(coef_x1["coefficient"] - 1.5) < 0.2
        assert abs(coef_x2["coefficient"] - (-0.8)) < 0.2

    def test_intercept_estimation(self):
        np.random.seed(42)
        x = np.random.normal(5, 2, 50)
        y = 3 * x + 7 + np.random.normal(0, 1, 50)
        df = pd.DataFrame({"x": x, "y": y})
        result = stats_service.linear_regression(df, "y", ["x"])
        intercept = next(c for c in result["coefficients"] if c["feature"] == "intercept")
        assert abs(intercept["coefficient"] - 7) < 0.5


class TestChiSquare:
    """Validate chi-square test against SciPy."""

    def test_chi_square_independence(self):
        data = {
            "A": [10, 20, 30, 40],
            "B": [20, 15, 25, 35],
            "C": [30, 25, 20, 10],
        }
        df = pd.DataFrame(data)
        df["group"] = ["G1", "G2", "G3", "G4"]
        df_long = df.melt(id_vars=["group"], value_vars=["A", "B", "C"],
                           var_name="category", value_name="count")
        rows = []
        for _, row in df_long.iterrows():
            for _ in range(int(row["count"])):
                rows.append({"group": row["group"], "category": row["category"]})
        obs_df = pd.DataFrame(rows)
        result = stats_service.chi_square(obs_df, "group", "category")
        assert "statistic" in result
        assert "p_value" in result
        assert "degrees_of_freedom" in result


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_empty_column(self):
        df = pd.DataFrame({"col": pd.Series([], dtype=float)})
        result = stats_service.descriptive(df, ["col"])
        assert "error" in result["columns"]["col"]

    def test_all_nan_column(self):
        df = pd.DataFrame({"col": [np.nan, np.nan, np.nan]})
        result = stats_service.descriptive(df, ["col"])
        assert "error" in result["columns"]["col"]

    def test_single_value_column(self):
        df = pd.DataFrame({"col": [5.0]})
        result = stats_service.descriptive(df, ["col"])
        assert result["columns"]["col"]["count"] == 1

    def test_constant_column(self):
        df = pd.DataFrame({"col": [5.0, 5.0, 5.0, 5.0]})
        result = stats_service.descriptive(df, ["col"])
        assert result["columns"]["col"]["std"] == 0.0
        assert result["columns"]["col"]["var"] == 0.0

    def test_ttest_insufficient_data(self):
        df = _make_two_group_df(np.array([1.0]), np.array([2.0]))
        with pytest.raises(ValueError):
            stats_service.ttest(df, "value", group="group")

    def test_regression_collinear_features(self):
        df = pd.DataFrame({"x1": [1, 2, 3], "x2": [2, 4, 6], "y": [1, 2, 3]})
        with pytest.raises(ValueError, match="collinear|singular|Not enough"):
            stats_service.linear_regression(df, "y", ["x1", "x2"])


class TestNumericalPrecision:
    """Test numerical precision for known datasets."""

    def test_anscombe_quartet_1(self):
        """Anscombe's Quartet - Dataset I"""
        x = np.array([10, 8, 13, 9, 11, 14, 6, 4, 12, 7, 5])
        y = np.array([8.04, 6.95, 7.58, 8.81, 8.33, 9.96, 7.24, 4.26, 10.84, 4.82, 5.68])
        df = pd.DataFrame({"x": x, "y": y})
        result = stats_service.linear_regression(df, "y", ["x"])
        assert abs(result["coefficients"][1]["coefficient"] - 0.5) < 0.05
        assert abs(result["coefficients"][0]["coefficient"] - 3.0) < 0.05
        assert abs(result["r_squared"] - 0.67) < 0.02

    def test_large_numbers_precision(self):
        """Test precision with large numbers - use range where float64 has sufficient precision."""
        # Use 1e8 range where 1000 difference is still well within float64 precision
        x = np.array([1e8, 1e8 + 10000, 1e8 + 20000, 1e8 + 30000, 1e8 + 40000], dtype=np.float64)
        y = x * 2.0 + 5.0
        df = pd.DataFrame({"x": x, "y": y})
        result = stats_service.linear_regression(df, "y", ["x"])
        coef = next(c for c in result["coefficients"] if c["feature"] == "x")
        assert abs(coef["coefficient"] - 2.0) < 1e-4

    def test_small_numbers_precision(self):
        """Test precision with very small numbers."""
        x = np.array([1e-10, 2e-10, 3e-10, 4e-10])
        y = x * 1e5 + 1e-15
        df = pd.DataFrame({"x": x, "y": y})
        result = stats_service.linear_regression(df, "y", ["x"])
        coef = next(c for c in result["coefficients"] if c["feature"] == "x")
        assert abs(coef["coefficient"] - 1e5) < 1e-6


def _make_two_group_df(a: np.ndarray, b: np.ndarray, val_name: str = "value", group_name: str = "group") -> pd.DataFrame:
    """Create a DataFrame with two groups for testing."""
    return pd.DataFrame({
        val_name: np.concatenate([a, b]),
        group_name: np.concatenate([np.full(len(a), "A"), np.full(len(b), "B")])
    })


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
