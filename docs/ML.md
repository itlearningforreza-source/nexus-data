# Machine Learning

Engine: `app/services/ml.py` (scikit-learn core; optional XGBoost/LightGBM/CatBoost integrations).

> Status: implemented but coverage limited (see [docs/REMAINING_WORK.md](REMAINING_WORK.md)).

## Supported

- **Tasks:** regression, classification, clustering, anomaly detection.
- **Data prep:** feature preprocessing (scale/encode), feature selection (importance, mutual info), train/test split (stratified), time-series-aware splits available via params.
- **Evaluation:** confusion matrix, precision/recall, F1, ROC-AUC, PR-AUC, MAE, RMSE, R², learning curves.
- **Hyperparameter tuning:** grid/random search.
- **Explainability:** feature importance, SHAP (integration), model persistence.
- **Experiment tracking:** MLflow integration (`mlflow_integration.py`).
- **Lifecycle:** worker `ml_train` job → MLModel/MLRun rows; `path="auto"` placeholder resolved to `storage/models/<id>/model.pkl` (module writes on save — verify).

## Anti-leakage discipline

- Fit on train only; evaluate on test; cross-validation optional.
- Time-series: user provides time index; use `TimeSeriesSplit`; no shuffled leakage.
- No synthetic labels.

## Planned validation (Tracked)

- Property tests vs sklearn reference for regression/classification on synthetic data.
- Evaluation-metric exports (PNG) — tests pending.

## Limitations

- `path="auto"` placeholder — model persistence partially wired.
- GPU integrations (XGBoost/CatBoost/PyTorch) are optional; not installed by default.
