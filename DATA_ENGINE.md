# Data Engine

The core data pipeline: **import → parse → profile → clean → transform → analyze → export → reproduce**.

## Storage

- **Canonical data:** `storage/canonical/<uuid>.parquet` — versioned analytical data (single source of truth).
- **Incoming:** `storage/incoming/<id>` — uploaded files during processing.
- **Profiles:** `cache/profile_<dataset_id>_v<version>.json` — cached per version, invalidated on clean/transform.
- **Exports:** `exports/` — generated files.

## Parsing (`app/services/datastore.py`)

Supported: CSV, TSV, TXT, XLSX, XLS, JSON, JSONL, Parquet, Feather.

- Extension allowlist (`SAFE_EXTENSIONS`), size limit (`MAX_UPLOAD_MB`, default 200), empty-file rejection.
- MIME signature checks: XLSX magic (`PK`), Feather magic (`FEA1`).
- Path traversal: filenames sanitized (`_safe_filename`).
- Column deduplication (`a`, `a_1`), empty markers normalized (`""`, `NA`, `N/A`, `NULL`, `nan`, ... → NaN).
- Large files parsed eagerly; parse errors are wrapped as `DataProcessingError` with safe messages.

## Profiling (`app/services/profile.py`)

Per column: name, dtype, null count/pct, unique count/cardinality ratio, sample values, top-5 values, min/max/mean/median/sum/std/var/quartiles/IQR, p5–p99 percentiles, mode, skewness/kurtosis.

Dataset-level: row count, column count, null cells, null %.

## Quality (`app/services/quality.py`)

- Completeness (null rate), validity (malformed dates, impossible values, suspicious IDs, casing issues), consistency, uniqueness (duplicate rows).
- Score = weighted combination of completeness/validity/consistency/uniqueness (0–100).
- Issues with severity, remediation suggestions, sorted by severity.

## Cleaning (`app/services/cleaning.py`)

`remove_duplicates, fill_missing (constant/mean/median/mode), drop_missing, ffill, bfill, interpolate, replace_values, regex_replace, trim, lowercase, uppercase, titlecase, parse_dates, fix_dtype, normalize_categories, detect_outliers, remove_outliers (IQR/zscore), winsorize, clip, drop_column`.

Validation: columns must exist; unknown ops raise `ValidationError`; source data is preserved (transforms create new versions).

## Transform/ETL (`app/services/pipeline.py`)

`select, filter (eq/neq/gt/gte/lt/lte/contains/startswith/endswith/in/notnull/isnull), rename, calculate (pandas eval), aggregate, join, union, pivot, unpivot, sort, group, normalize (minmax/zscore/log/rank), encode, sample, dropna, fillna, slice`.

Stored as `Transformations` rows (`steps` JSON) for versioning.

## SQL (`app/services/sql_engine.py`)

DuckDB, in-memory, with:
- Allowlist validation (read-only statements only) — see `API_DOCUMENTATION.md`.
- Row cap (5000), column cap (100), 1 GB memory limit, 2 threads, external access disabled.
- Read-only by design; connection closed after each query.

## File-size & memory safety

- Uploads capped by `MAX_UPLOAD_MB`.
- Profile/preview operate on in-memory DataFrames; files >100 MB raise `DataProcessingError` for supported paths where feasible.

## Known limitations

- pandas is the primary engine (Python), not DuckDB/Polars for the workspace dataframes.
- Large-dataset ingestion is capped by `MAX_UPLOAD_MB` (200 MB default).
