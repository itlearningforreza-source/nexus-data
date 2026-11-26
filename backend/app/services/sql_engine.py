from __future__ import annotations

import logging
import re
import time
from typing import Any

import duckdb
import pandas as pd

from app.core.errors import SQLSafetyError, DataProcessingError

logger = logging.getLogger("nexus")

ALLOWED_FIRST_KEYWORDS = frozenset({
    "select", "with", "explain", "values", "show", "describe", "pragma"
})

BLOCKED_KEYWORDS = re.compile(
    r"\b(insert|update|delete|drop|alter|create|attach|detach|install|load|copy|call|import|export|security_integration|transaction|begin|commit|rollback|savepoint|release|vacuum|analyze|checkpoint|grant|revoke|set|reset)\b",
    re.IGNORECASE,
)

FILE_IO_FUNCTIONS = re.compile(
    r"\b(read_csv|read_parquet|read_json|read_csv_auto|glob|write_csv|write_parquet|copy|read_blob|write_blob)\s*\(",
    re.IGNORECASE,
)

PRAGMA_BLOCKED = re.compile(
    r"\bpragma\s+(?:journal_mode|synchronous|locking_mode|temp_store|page_size|cache_size|mmap_size|wal_autocheckpoint|foreign_keys|secure_delete|trusted_schema|enable_external_access|threads|memory_limit)\s*=",
    re.IGNORECASE,
)


def _safe_table(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]", "_", name or "t")


def _strip_strings_and_comments(sql: str) -> str:
    out = []
    i = 0
    in_str = False
    quote = ""
    in_line_comment = False
    in_block_comment = False
    
    while i < len(sql):
        ch = sql[i]
        
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
                out.append(ch)
            else:
                out.append(" ")
            i += 1
            continue
        
        if in_block_comment:
            if ch == "*" and i + 1 < len(sql) and sql[i + 1] == "/":
                in_block_comment = False
                out.append(" ")
                i += 2
            else:
                out.append(" ")
                i += 1
            continue
        
        if not in_str:
            if ch == "-" and i + 1 < len(sql) and sql[i + 1] == "-":
                in_line_comment = True
                out.append(" ")
                out.append(" ")
                i += 2
                continue
            if ch == "/" and i + 1 < len(sql) and sql[i + 1] == "*":
                in_block_comment = True
                out.append(" ")
                out.append(" ")
                i += 2
                continue
        
        if in_str:
            out.append(" ")
            if ch == quote:
                if i + 1 < len(sql) and sql[i + 1] == quote:
                    out.append(" ")
                    i += 2
                    continue
                in_str = False
            i += 1
            continue
        
        if ch in ("\'", '"', "`"):
            in_str = True
            quote = ch
            out.append(" ")
            i += 1
            continue
        
        out.append(ch)
        i += 1
    
    return "".join(out)


def validate_sql(sql: str) -> str:
    if not sql or not sql.strip():
        raise SQLSafetyError("Empty query not allowed.")
    
    stripped = _strip_strings_and_comments(sql)
    
    first_line = stripped.lstrip().split("\n")[0].lstrip()
    match = re.match(r"^([a-zA-Z]+)\b", first_line)
    if not match or match.group(1).lower() not in ALLOWED_FIRST_KEYWORDS:
        raise SQLSafetyError(
            "Only read-only analytical queries are allowed. "
            "Supported: SELECT, WITH (CTE), EXPLAIN, VALUES, SHOW, DESCRIBE, PRAGMA."
        )
    
    if BLOCKED_KEYWORDS.search(stripped):
        raise SQLSafetyError("Query contains prohibited statements (DDL/DML/transaction control).")
    
    if FILE_IO_FUNCTIONS.search(stripped):
        raise SQLSafetyError("File I/O functions are not permitted.")
    
    if PRAGMA_BLOCKED.search(stripped):
        raise SQLSafetyError("Modifying PRAGMA settings is not permitted.")
    
    return sql


class SQLResult:
    def __init__(self, columns: list[str], rows: list[list[Any]], row_count: int,
                 truncated: bool, execution_time_ms: float, byte_size: int):
        self.columns = columns
        self.rows = rows
        self.row_count = row_count
        self.truncated = truncated
        self.execution_time_ms = execution_time_ms
        self.byte_size = byte_size

    def to_dict(self) -> dict[str, Any]:
        return {
            "columns": self.columns,
            "rows": self.rows,
            "row_count": self.row_count,
            "truncated": self.truncated,
            "execution_time_ms": round(self.execution_time_ms, 2),
            "byte_size": self.byte_size,
        }


MAX_ROWS = 5_000
MAX_COLS = 100


def execute_sql(sql: str, tables: dict[str, pd.DataFrame],
                limit: int = MAX_ROWS) -> SQLResult:
    validate_sql(sql)
    
    if not tables:
        raise DataProcessingError("No dataset is available as an SQL table. Select or upload one first.")
    
    conn = duckdb.connect()
    try:
        conn.execute("SET enable_external_access=false")
        conn.execute("SET memory_limit='1GB'")
        conn.execute("SET threads=2")
        conn.execute("SET preserve_insertion_order=false")
        
        for name, df in tables.items():
            safe = _safe_table(name)
            clean_df = df.copy()
            for col in clean_df.columns:
                if clean_df[col].dtype == 'object':
                    clean_df[col] = clean_df[col].astype('string')
            conn.register(safe, clean_df)
        
        start = time.perf_counter()
        limited_sql = f"SELECT * FROM (\n{sql}\n) AS _nexus_limit LIMIT {limit}"
        result = conn.execute(limited_sql)
        df = result.fetchdf()
        elapsed = (time.perf_counter() - start) * 1000
        
        columns = [str(c) for c in df.columns[:MAX_COLS]]
        df = df.iloc[:, :MAX_COLS]
        
        total = len(df)
        try:
            count_sql = f"SELECT COUNT(*) FROM (\n{sql}\n) AS _nexus_count"
            total = int(conn.execute(count_sql).fetchone()[0])
        except Exception as e:
            logger.debug("Failed to get total count: %s", e)
            total = len(df)
        
        df = df.fillna(value={"": None})
        rows = df.where(pd.notna(df), None).values.tolist()
        truncated = total > len(rows)
        byte_size = int(df.memory_usage(deep=True).sum())
        
        return SQLResult(columns, rows, int(total), truncated, elapsed, byte_size)
    
    except SQLSafetyError:
        raise
    except Exception as exc:
        raise DataProcessingError(
            "The SQL query could not be executed.",
            detail={"error": _safe_user_message(str(exc))},
        ) from exc
    finally:
        try:
            conn.close()
        except Exception as e:
            logger.debug("Failed to close connection: %s", e)


def _safe_user_message(msg: str) -> str:
    if "does not exist" in msg or "not found" in msg:
        return "One or more tables or columns do not exist. Check the schema explorer."
    if "syntax error" in msg.lower():
        return "SQL syntax error. Check your query."
    if "type mismatch" in msg.lower() or "cannot cast" in msg.lower():
        return "Data type mismatch in query."
    return msg[:500]
