"""Security fuzz tests: SQL injection red-team and parser robustness."""
from __future__ import annotations

import pandas as pd
import pytest

from app.core.errors import SQLSafetyError
from app.services import sql_engine


@pytest.fixture()
def tables():
    return {"demo": pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})}


def test_comment_smuggling_is_neutralized(tables):
    """Comments are stripped during validation: smuggled writes in comments do
    not execute, and the statement that remains is read-only."""
    sql = "SELECT b FROM demo WHERE b = 'DROP TABLE demo' -- drop it"
    res = sql_engine.execute_sql(sql, tables)
    assert res.row_count == 0
    # The table must still exist and be intact afterwards.
    assert sql_engine.execute_sql("SELECT COUNT(*) FROM demo", tables).rows[0][0] == 3


def test_quoted_string_tricks_are_safe(tables):
    # 'DROP TABLE demo' inside a string literal must not trip the safety check
    # nor execute anything when the query is a SELECT.
    sql = "SELECT b FROM demo WHERE b = 'DROP TABLE demo'"
    res = sql_engine.execute_sql(sql, tables)
    assert res.row_count == 0


def test_union_read_only_allowed(tables):
    sql = "SELECT a FROM demo UNION SELECT a FROM demo"
    res = sql_engine.execute_sql(sql, tables)
    assert res.row_count == 3


def test_explain_select_allowed(tables):
    sql_engine.validate_sql("EXPLAIN SELECT a FROM demo")


def test_multiple_statements_with_leading_select_blocked_if_any_write(tables):
    with pytest.raises(SQLSafetyError):
        sql_engine.validate_sql("SELECT 1; INSERT INTO demo VALUES (1, 'q')")


def test_statement_tricks_bypassing_first_keyword(tables):
    # Attempts to hide the first keyword with comments are still checked.
    for sql in [
        "-- hi\nDROP TABLE demo",           # comment-only start + write
        "/* c */ DROP TABLE demo",          # block comment + write
    ]:
        with pytest.raises(SQLSafetyError):
            sql_engine.validate_sql(sql)


def test_whitespace_before_select_is_allowed(tables):
    sql_engine.validate_sql("   \n  SELECT * FROM demo")


def test_mutated_select_stays_safe(tables):
    """A small fuzz set of SELECT mutations: allowed, and the table survives."""
    sql = "SELECT a, b FROM demo WHERE a > 0"
    mutations = [
        sql + " -- comment",
        sql + "/* comment */",
        "  " + sql,
        sql.upper(),
        sql.replace(">", ">="),
        sql.replace("SELECT", "  select  "),
    ]
    for m in mutations:
        res = sql_engine.execute_sql(m, tables)
        assert res.row_count == 3


def test_no_sql_after_execution_mutates_tables(tables):
    """Regression: blocked statements must not change the table."""
    before = sql_engine.execute_sql("SELECT COUNT(*) FROM demo", tables).rows[0][0]
    for bad in ["INSERT INTO demo VALUES (9, 'q')", "DELETE FROM demo", "DROP TABLE demo"]:
        with pytest.raises(SQLSafetyError):
            sql_engine.execute_sql(bad, tables)
    after = sql_engine.execute_sql("SELECT COUNT(*) FROM demo", tables).rows[0][0]
    assert before == after == 3
