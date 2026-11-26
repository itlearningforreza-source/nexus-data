"""Unit tests for the data storage/parsing layer (datastore)."""
from __future__ import annotations

import pandas as pd
import pytest

from app.core.config import settings
from app.core.errors import DataProcessingError, ValidationError
from app.services.datastore import _safe_filename, parse_file, parse_nulls, validate_upload


def test_validate_upload_accepts_csv(tmp_path):
    p = tmp_path / "data.csv"
    p.write_bytes(b"a,b\n1,2\n")
    safe_name, ext, store_id = validate_upload("data.csv", p.read_bytes())
    assert ext == ".csv"
    assert safe_name == "data.csv"
    assert store_id.endswith(".csv")


def test_validate_upload_accepts_parquet(tmp_path):
    p = tmp_path / "data.parquet"
    df = pd.DataFrame({"a": [1]})
    df.to_parquet(p, index=False)
    _, ext, _ = validate_upload("data.parquet", p.read_bytes())
    assert ext == ".parquet"


def test_validate_upload_rejects_unknown_extension():
    with pytest.raises(ValidationError):
        validate_upload("evil.exe", b"MZ")


def test_validate_upload_rejects_empty_file():
    with pytest.raises(ValidationError):
        validate_upload("empty.csv", b"")


def test_validate_upload_rejects_oversized_file(monkeypatch):
    monkeypatch.setattr(settings, "MAX_UPLOAD_MB", 1)
    with pytest.raises(ValidationError):
        validate_upload("big.csv", b"x" * (1024 * 1024 + 10))


def test_safe_filename_sanitizes_path_traversal():
    assert _safe_filename("../../etc/passwd") == "passwd"
    assert len(_safe_filename("a" * 500)) <= 200


def test_parse_nulls_normalizes_markers():
    df = pd.DataFrame({"a": ["", "NA", "NULL", "nan", "x", "NaN"]})
    out = parse_nulls(df)
    assert out["a"].isna().sum() == 5
    assert out["a"].iloc[4] == "x"


def test_parse_file_csv_returns_dataframe(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text("a,b\n1,2\n3,4\n")
    df = parse_file(p, ".csv")
    assert list(df.columns) == ["a", "b"]
    assert len(df) == 2


def test_parse_file_normalizes_dupes_columns(tmp_path):
    # pandas mangles duplicate header names to 'a.1' on read; the key is that
    # columns stay unique and parseable.
    p = tmp_path / "t.csv"
    p.write_text("a,a\n1,2\n")
    df = parse_file(p, ".csv")
    assert list(df.columns) == ["a", "a.1"]
    assert len(df.columns) == len(set(df.columns))


def test_parse_file_normalizes_empty_markers(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text("a\nNA\nNULL\nx\n")
    df = parse_file(p, ".csv")
    assert df["a"].isna().sum() == 2


def test_parse_file_invalid_content_raises(tmp_path):
    p = tmp_path / "t.csv"
    p.write_bytes(b"\x00\x01\x02\x03\x04")
    with pytest.raises(DataProcessingError):
        parse_file(p, ".csv")


def test_parse_file_empty_dataset_raises(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text("a,b\n")
    with pytest.raises(DataProcessingError):
        parse_file(p, ".csv")
