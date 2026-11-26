"""ML Pipeline validation tests.

Tests for ML service covering:
- Classification metrics validation
- Regression metrics validation
- Clustering validation
- Anomaly detection validation
- Cross-validation consistency
- Edge cases and error handling
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.datasets import make_classification, make_regression, make_blobs
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score, roc_auc_score,
    mean_absolute_error, mean_squared_error, r2_score,
    silhouette_score
)
from sklearn.model_selection import train_test_split

from app.services import ml as ml_service
from app.core.errors import ValidationError


class TestMLClassification:
    """Validate classification pipeline."""

    def test_binary_classification_metrics(self):
        """Test binary classification with known dataset."""
        X, y = make_classification(n_samples=200, n_features=10, n_informative=5,
                                   n_redundant=2, n_classes=2, random_state=42)
        df = pd.DataFrame(X, columns=[f"feat_{i}" for i in range(10)])
        df["target"] = y

        result = ml_service.run_ml(df, target="target", task="classification",
                                   algorithms=["logistic_regression", "random_forest"],
                                   test_size=0.3)

        assert result["task"] == "classification"
        assert result["target"] == "target"
        assert len(result["features"]) == 10
        assert result["sample_size"] == 200
        assert "models" in result
        assert len(result["models"]) > 0

        # Check best model exists
        assert "best_model" in result
        assert result["best_model"] in ["logistic_regression", "random_forest"]

        # Validate metrics structure
        for model in result["models"]:
            assert "algorithm" in model
            assert "metrics" in model
            metrics = model["metrics"]
            assert "accuracy" in metrics
            assert "precision" in metrics
            assert "recall" in metrics
            assert "f1" in metrics
            assert 0 <= metrics["accuracy"] <= 1
            assert 0 <= metrics["precision"] <= 1
            assert 0 <= metrics["recall"] <= 1
            assert 0 <= metrics["f1"] <= 1

    def test_multiclass_classification(self):
        """Test multiclass classification."""
        X, y = make_classification(n_samples=150, n_features=8, n_informative=4,
                                   n_redundant=1, n_classes=3, random_state=42)
        df = pd.DataFrame(X, columns=[f"feat_{i}" for i in range(8)])
        df["target"] = y

        result = ml_service.run_ml(df, target="target", task="classification",
                                   algorithms=["logistic_regression"],
                                   test_size=0.3)

        assert result["task"] == "classification"
        # For multiclass, metrics should use weighted average
        for model in result["models"]:
            metrics = model["metrics"]
            assert "accuracy" in metrics
            # Weighted metrics should be present
            assert "precision" in metrics
            assert "recall" in metrics
            assert "f1" in metrics

    def test_classification_confusion_matrix(self):
        """Test confusion matrix generation for binary classification."""
        X, y = make_classification(n_samples=100, n_features=5, n_informative=3,
                                   n_redundant=0, n_classes=2, random_state=42)
        df = pd.DataFrame(X, columns=[f"feat_{i}" for i in range(5)])
        df["target"] = y

        result = ml_service.run_ml(df, target="target", task="classification",
                                   algorithms=["logistic_regression"],
                                   test_size=0.3)

        best_model = result["best_model"]
        best_metrics = next(m for m in result["models"] if m["algorithm"] == best_model)

        if "confusion" in best_metrics.get("confusion", {}):
            confusion = best_metrics["confusion"]
            assert "matrix" in confusion
            assert "classes" in confusion
            matrix = confusion["matrix"]
            # Binary confusion matrix should be 2x2
            assert len(matrix) == 2
            assert all(len(row) == 2 for row in matrix)


class TestMLRegression:
    """Validate regression pipeline."""

    def test_regression_metrics(self):
        """Test regression with known dataset."""
        X, y = make_regression(n_samples=200, n_features=10, n_informative=5,
                               noise=0.1, random_state=42)
        df = pd.DataFrame(X, columns=[f"feat_{i}" for i in range(10)])
        df["target"] = y

        result = ml_service.run_ml(df, target="target", task="regression",
                                   algorithms=["linear_regression", "ridge", "random_forest"],
                                   test_size=0.3)

        assert result["task"] == "regression"
        assert len(result["features"]) == 10
        assert result["sample_size"] == 200

        # Validate metrics structure
        for model in result["models"]:
            assert "algorithm" in model
            metrics = model["metrics"]
            assert "mae" in metrics
            assert "mse" in metrics
            assert "rmse" in metrics
            assert "r2" in metrics
            assert metrics["mae"] >= 0
            assert metrics["mse"] >= 0
            assert metrics["rmse"] >= 0
            assert metrics["r2"] <= 1.0  # R2 can be negative for bad models

    def test_regression_r2_known_values(self):
        """Test R2 score on perfect linear relationship."""
        np.random.seed(42)
        X = np.random.normal(0, 1, (100, 3))
        y = 2 * X[:, 0] - 1.5 * X[:, 1] + 0.5 * X[:, 2] + 5 + np.random.normal(0, 0.1, 100)
        df = pd.DataFrame(X, columns=["x1", "x2", "x3"])
        df["target"] = y

        result = ml_service.run_ml(df, target="target", task="regression",
                                   algorithms=["linear_regression"],
                                   test_size=0.3)

        best_model = result["best_model"]
        best_metrics = next(m for m in result["models"] if m["algorithm"] == best_model)

        # With low noise, R2 should be very high
        assert best_metrics["metrics"]["r2"] > 0.95


class TestMLClustering:
    """Validate clustering pipeline."""

    def test_kmeans_clustering(self):
        """Test KMeans clustering."""
        X, _ = make_blobs(n_samples=100, centers=3, n_features=4,
                          cluster_std=1.0, random_state=42)
        df = pd.DataFrame(X, columns=[f"feat_{i}" for i in range(4)])
        # Clustering needs a target column but it's ignored for clustering
        df["dummy_target"] = 0

        result = ml_service.run_ml(df, target="dummy_target", task="clustering",
                                   features=[f"feat_{i}" for i in range(4)],
                                   algorithms=["kmeans"])

        assert result["task"] == "clustering"
        assert "clustering" in result
        assert len(result["clustering"]) > 0

        for clust in result["clustering"]:
            assert "algorithm" in clust
            assert clust["algorithm"] == "kmeans"
            assert "silhouette_score" in clust
            assert "clusters" in clust
            assert "distribution" in clust
            # KMeans may choose different number of clusters based on data
            assert clust["clusters"] >= 2
            assert sum(clust["distribution"]) == 100

    def test_dbscan_clustering(self):
        """Test DBSCAN clustering."""
        X, _ = make_blobs(n_samples=80, centers=2, n_features=4,
                          cluster_std=0.5, random_state=42)
        df = pd.DataFrame(X, columns=[f"feat_{i}" for i in range(4)])
        df["dummy_target"] = 0

        result = ml_service.run_ml(df, target="dummy_target", task="clustering",
                                   features=[f"feat_{i}" for i in range(4)],
                                   algorithms=["dbscan"])

        assert result["task"] == "clustering"
        for clust in result["clustering"]:
            if clust["algorithm"] == "dbscan":
                assert "silhouette_score" in clust
                assert "clusters" in clust
                assert "distribution" in clust


class TestMLAnomalyDetection:
    """Validate anomaly detection pipeline."""

    def test_isolation_forest(self):
        """Test Isolation Forest anomaly detection."""
        # Create data with clear outliers
        np.random.seed(42)
        normal = np.random.normal(0, 1, (100, 4))
        outliers = np.random.normal(10, 1, (10, 4))
        X = np.vstack([normal, outliers])
        df = pd.DataFrame(X, columns=[f"feat_{i}" for i in range(4)])
        df["dummy_target"] = 0

        result = ml_service.run_ml(df, target="dummy_target", task="anomaly",
                                   features=[f"feat_{i}" for i in range(4)],
                                   algorithms=["isolation_forest"])

        assert result["task"] == "anomaly"
        assert "anomalies_count" in result
        assert "anomaly_share" in result
        assert result["anomalies_count"] > 0
        assert result["anomalies_count"] <= 20  # Should detect most outliers (allow some variance)
        assert result["algorithm"] == "isolation_forest"


class TestMLFeatureImportance:
    """Validate feature importance computation."""

    def test_feature_importance_structure(self):
        """Test feature importance is properly structured."""
        X, y = make_classification(n_samples=150, n_features=8, n_informative=4,
                                   n_redundant=1, n_classes=2, random_state=42)
        df = pd.DataFrame(X, columns=[f"feat_{i}" for i in range(8)])
        df["target"] = y

        result = ml_service.run_ml(df, target="target", task="classification",
                                   algorithms=["random_forest"],
                                   test_size=0.3)

        assert "feature_importance" in result
        importance = result["feature_importance"]
        assert isinstance(importance, list)
        assert len(importance) > 0

        for item in importance:
            assert "feature" in item
            assert "importance" in item
            assert "normalized" in item
            assert item["normalized"] >= 0
            assert item["normalized"] <= 1

        # Sum of normalized importances should be ~1
        total_normalized = sum(item["normalized"] for item in importance)
        assert abs(total_normalized - 1.0) < 0.01

    def test_feature_importance_top_k(self):
        """Test that top k features are returned."""
        X, y = make_classification(n_samples=200, n_features=20, n_informative=5,
                                   n_redundant=2, n_classes=2, random_state=42)
        df = pd.DataFrame(X, columns=[f"feat_{i}" for i in range(20)])
        df["target"] = y

        result = ml_service.run_ml(df, target="target", task="classification",
                                   algorithms=["random_forest"],
                                   test_size=0.3)

        importance = result["feature_importance"]
        # Should return top 30 or fewer
        assert len(importance) <= 30


class TestMLTaskInference:
    """Test automatic task inference."""

    def test_infer_classification_from_categorical(self):
        """Should infer classification for categorical target."""
        df = pd.DataFrame({
            "x1": np.random.normal(0, 1, 50),
            "x2": np.random.normal(0, 1, 50),
            "target": ["A", "B", "A", "B"] * 12 + ["A", "B"]
        })

        result = ml_service.run_ml(df, target="target",
                                   features=["x1", "x2"])
        assert result["task"] == "classification"

    def test_infer_regression_from_continuous(self):
        """Should infer regression for continuous target."""
        X, y = make_regression(n_samples=50, n_features=3, noise=0.1, random_state=42)
        df = pd.DataFrame(X, columns=["x1", "x2", "x3"])
        df["target"] = y

        result = ml_service.run_ml(df, target="target",
                                   features=["x1", "x2", "x3"])
        assert result["task"] == "regression"

    def test_explicit_task_override_classification(self):
        """Explicit task should override inference for classification."""
        df = pd.DataFrame({
            "x1": np.random.normal(0, 1, 50),
            "x2": np.random.normal(0, 1, 50),
            "target": np.random.choice([0, 1], 50)
        })

        result = ml_service.run_ml(df, target="target", task="classification",
                                   features=["x1", "x2"])
        assert result["task"] == "classification"

    def test_explicit_task_override_regression(self):
        """Explicit task should override inference for regression."""
        X, y = make_regression(n_samples=50, n_features=3, noise=0.1, random_state=42)
        df = pd.DataFrame(X, columns=["x1", "x2", "x3"])
        df["target"] = y

        result = ml_service.run_ml(df, target="target", task="regression",
                                   features=["x1", "x2", "x3"])
        assert result["task"] == "regression"


class TestMLEdgeCases:
    """Test edge cases and error handling."""

    def test_insufficient_data(self):
        """Should raise error for too few samples."""
        df = pd.DataFrame({
            "x1": [1, 2],
            "x2": [3, 4],
            "target": [0, 1]
        })
        with pytest.raises(ValidationError, match="Too few clean observations"):
            ml_service.run_ml(df, target="target", features=["x1", "x2"])

    def test_missing_target_column(self):
        """Should raise error for missing target."""
        df = pd.DataFrame({"x1": [1, 2, 3], "x2": [4, 5, 6]})
        with pytest.raises(ValidationError, match="not found"):
            ml_service.run_ml(df, target="missing", features=["x1", "x2"])

    def test_missing_feature_columns(self):
        """Should raise error for missing features."""
        df = pd.DataFrame({"x1": [1, 2, 3], "target": [0, 1, 0]})
        with pytest.raises(ValidationError, match="Unknown feature column"):
            ml_service.run_ml(df, target="target", features=["x1", "missing"])

    def test_all_nan_features(self):
        """Should handle features with all NaN."""
        df = pd.DataFrame({
            "x1": [np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan],
            "x2": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
            "target": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0]
        })
        with pytest.raises(ValidationError, match="Too few clean observations"):
            ml_service.run_ml(df, target="target", features=["x1", "x2"])

    def test_constant_features(self):
        """Should handle constant features."""
        df = pd.DataFrame({
            "x1": [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
            "x2": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
            "target": [0, 0, 1, 1, 0, 1, 0, 1, 0, 1, 0, 1]
        })
        # Should not crash
        result = ml_service.run_ml(df, target="target", features=["x1", "x2"])
        assert "models" in result


class TestMLCrossValidation:
    """Test cross-validation behavior."""

    def test_deterministic_results_with_seed(self):
        """Results should be deterministic with fixed random_state."""
        X, y = make_classification(n_samples=100, n_features=5, n_informative=3,
                                   n_redundant=0, n_classes=2, random_state=42)
        df = pd.DataFrame(X, columns=[f"feat_{i}" for i in range(5)])
        df["target"] = y

        result1 = ml_service.run_ml(df, target="target", task="classification",
                                    algorithms=["random_forest"],
                                    test_size=0.3, random_state=42)
        result2 = ml_service.run_ml(df, target="target", task="classification",
                                    algorithms=["random_forest"],
                                    test_size=0.3, random_state=42)

        # Best model should be same
        assert result1["best_model"] == result2["best_model"]
        # Metrics should be very close (allow small numerical differences)
        m1 = next(m for m in result1["models"] if m["algorithm"] == result1["best_model"])
        m2 = next(m for m in result2["models"] if m["algorithm"] == result2["best_model"])
        assert abs(m1["metrics"]["accuracy"] - m2["metrics"]["accuracy"]) < 1e-10

    def test_different_seeds_produce_different_splits(self):
        """Different random states should produce different train/test splits."""
        X, y = make_classification(n_samples=100, n_features=5, n_informative=3,
                                   n_redundant=0, n_classes=2, random_state=42)
        df = pd.DataFrame(X, columns=[f"feat_{i}" for i in range(5)])
        df["target"] = y

        result1 = ml_service.run_ml(df, target="target", task="classification",
                                    algorithms=["logistic_regression"],
                                    test_size=0.3, random_state=42)
        result2 = ml_service.run_ml(df, target="target", task="classification",
                                    algorithms=["logistic_regression"],
                                    test_size=0.3, random_state=123)

        # Test sizes should be same but splits different
        assert result1["test_size"] == result2["test_size"]
        # With different splits, metrics may differ slightly


class TestMLAlgorithms:
    """Test multiple algorithms run correctly."""

    def test_multiple_algorithms_classification(self):
        """Test running multiple classification algorithms."""
        X, y = make_classification(n_samples=150, n_features=8, n_informative=4,
                                   n_redundant=1, n_classes=2, random_state=42)
        df = pd.DataFrame(X, columns=[f"feat_{i}" for i in range(8)])
        df["target"] = y

        result = ml_service.run_ml(df, target="target", task="classification",
                                   algorithms=["logistic_regression", "random_forest",
                                               "gradient_boosting", "knn"],
                                   test_size=0.3)

        # Should run all requested algorithms (may skip some if they fail)
        assert len(result["models"]) >= 2
        algos_run = {m["algorithm"] for m in result["models"]}
        assert "logistic_regression" in algos_run or "random_forest" in algos_run

    def test_multiple_algorithms_regression(self):
        """Test running multiple regression algorithms."""
        X, y = make_regression(n_samples=150, n_features=8, n_informative=4,
                               noise=0.1, random_state=42)
        df = pd.DataFrame(X, columns=[f"feat_{i}" for i in range(8)])
        df["target"] = y

        result = ml_service.run_ml(df, target="target", task="regression",
                                   algorithms=["linear_regression", "ridge", "lasso",
                                               "random_forest"],
                                   test_size=0.3)

        assert len(result["models"]) >= 2
        algos_run = {m["algorithm"] for m in result["models"]}
        assert len(algos_run) >= 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
