"""SQL engine safety tests (read-only allowlist, injection resistance)."""
from __future__ import annotations

import pandas as pd
import pytest

from app.core.errors import DataProcessingError, SQLSafetyError
from app.services import sql_engine


@pytest.fixture()
def tables():
    df = pd.DataFrame({"a": [1, 2, 3, 4, 5], "b": ["x", "y", "z", "w", "v"], "c": [1.5, 2.5, 3.5, 4.5, 5.5]})
    return {"demo": df}


# ── Allowed read-only statements ────────────────────────────────────────────
def test_select_allowed(tables):
    res = sql_engine.execute_sql("SELECT * FROM demo", tables)
    assert res.row_count >= 1
    assert {"a", "b", "c"} <= set(res.columns)


def test_select_with_where_allowed(tables):
    res = sql_engine.execute_sql("SELECT a, c FROM demo WHERE a > 2", tables)
    assert all(r[0] > 2 for r in res.rows)


def test_select_aggregate_allowed(tables):
    res = sql_engine.execute_sql("SELECT COUNT(*) AS n FROM demo", tables)
    assert res.rows[0][0] == 5


def test_select_cte_allowed(tables):
    res = sql_engine.execute_sql("WITH t AS (SELECT a FROM demo) SELECT SUM(a) AS s FROM t", tables)
    assert res.rows[0][0] == 15


def test_missing_table_raises_data_processing_error(tables):
    with pytest.raises(DataProcessingError):
        sql_engine.execute_sql("SELECT * FROM nope", tables)


def test_no_tables_raises_data_processing_error():
    with pytest.raises(DataProcessingError):
        sql_engine.execute_sql("SELECT 1", {})


# ── Blocked statements ───────────────────────────────────────────────────────
@pytest.mark.parametrize("sql", [
    "INSERT INTO demo VALUES (9, 'q', 1.0)",
    "UPDATE demo SET a = 99",
    "DELETE FROM demo",
    "DROP TABLE demo",
    "ALTER TABLE demo ADD COLUMN z INT",
    "CREATE TABLE t (a INT)",
    "ATTACH DATABASE '/tmp/evil.db' AS evil",
    "INSTALL httpfs",
    "LOAD httpfs",
    "CALL some_proc()",
    "SET a = 1",
    "VACUUM",
    "EXPLAIN INSERT INTO demo VALUES (1)",
])
def test_unsafe_statements_blocked(tables, sql):
    with pytest.raises(SQLSafetyError):
        sql_engine.execute_sql(sql, tables)


def test_read_csv_blocked(tables):
    with pytest.raises(SQLSafetyError):
        sql_engine.execute_sql("SELECT * FROM read_csv('/etc/passwd')", tables)


def test_write_functions_blocked(tables):
    with pytest.raises(SQLSafetyError):
        sql_engine.execute_sql("SELECT write_parquet(1, 'x')", tables)


def test_uppercase_ddl_blocked(tables):
    with pytest.raises(SQLSafetyError):
        sql_engine.validate_sql("DROP TABLE demo")


def test_blocked_keyword_in_string_literal_is_not_executed(tables):
    # Even though the DDL text appears in a string literal, the statement is
    # read-only and the table must remain intact.
    sql = "SELECT b FROM demo WHERE b = 'DROP TABLE demo'"
    res = sql_engine.execute_sql(sql, tables)
    assert res.row_count == 0  # no match; the demo table still exists afterwards


def test_injection_attempt_with_semicolon_is_rejected(tables):
    with pytest.raises(SQLSafetyError):
        sql_engine.validate_sql("SELECT 1; DROP TABLE demo; --")


# ── Validation helpers ───────────────────────────────────────────────────────
def test_validate_sql_strips_comments_and_strings():
    out = sql_engine._strip_strings_and_comments("SELECT 'a' -- comment")
    assert "a" not in out  # string content removed


def test_execute_sql_result_contract(tables):
    res = sql_engine.execute_sql("SELECT * FROM demo LIMIT 2", tables)
    assert isinstance(res.columns, list)
    assert isinstance(res.rows, list)
    assert res.truncated is False
    assert res.row_count == 2
    d = res.to_dict()
    assert d["row_count"] == 2
