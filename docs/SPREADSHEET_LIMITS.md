# Spreadsheet Limits

The spreadsheet module (`app/services/formula_engine.py`, `app/api/endpoints/spreadsheet.py`,
`frontend/src/components/dataset/Spreadsheet.tsx`) implements a **subset** of Excel-compatible
semantics. It is **not** a full Excel/LibreOffice replacement.

## What is implemented

- AST-based recursive-descent parser. **`eval()`/`exec()` are never used.**
- Cell references: `A1`, `$A$1`, `$A1`, `A$1`, `A1:B2`, `Sheet2!A1`, `'Sheet Name'!A1`, full-column `A:A`, full-row `1:1`.
- Operators: `+ - * / ^ & = <> < > <= >=`, unary `+`/`-`, postfix `%`, array literal `{1,2,3}`.
- Circular-reference detection (`#REF!` / `#CIRC!`), error propagation (`#DIV/0!`, `#N/A`, `#NAME?`, `#REF!`, `#VALUE!`, `#NUM!`, `#CALC!`), `IFERROR`, `IFNA`.
- Dependency graph (`get_dependencies`, `get_dependents`), `recalculate`, `recalculate` returns `{"Sheet!A1": value}`.
- Named ranges (`create_named_range`, `list_named_ranges`); named ranges are stored per workbook.

## Supported functions

```
ABS AND AVERAGE AVERAGEIF CONCAT CONCATENATE CORREL COUNT COUNTA COUNTIF
DATE DAY EOMONTH EXP FALSE HLOOKUP IF IFERROR IFNA INDEX INDIRECT INTERCEPT
LEFT LEN LN LOG LOG10 LOWER MATCH MAX MID MIN MONTH NOT NOW OR PERCENTILE
PI POWER PROPER QUARTILE RIGHT ROUND ROUNDDOWN ROUNDUP SLOPE SQRT STDEV
STDEV.P STDEV.S SUM SUMIF TEXT TODAY TRIM TRUE UPPER VAR VAR.P VLOOKUP WEEKDAY YEAR
```

See `GET /api/v1/spreadsheet/functions` for live metadata. `ROUND` rounds half **away from zero** (Excel-compatible), not banker's rounding.

## NOT implemented (honest gaps)

- No `SUMIFS`, `COUNTIFS`, `XLOOKUP`, `FILTER`, `SORT`, `UNIQUE`, `SEQUENCE`, `IFS`, `SWITCH`, `CHOOSE`, `OFFSET`, `INDIRECT` range rewriting, `LET`, `LAMBDA`.
- No array spilling into adjacent cells; array results are returned as lists / require array-aware consumers.
- No `VLOOKUP`/`HLOOKUP` fuzzy string matching; approximate match assumes ascending numeric order.
- `DATE` normalizes out-of-range month/day (e.g. `DATE(2024,13,1)` -> Jan 1 2025); no `DATEVALUE`/`TIMEVALUE`.
- `TODAY`/`NOW` evaluate at call time; no automatic volatile recalculation.
- `TEXT` supports a small subset of format codes.
- No macros, no external workbook references, no named-formula scoping, no iterative calculation.
- Workbooks are kept in-process (`_workbooks`); not persisted to the database/XLSX and not shared across workers. (Documented limitation.)
- `MATCH` `match_type` 1/-1 assumes sorted input.

## Security

Formulas are parsed to an AST and evaluated by a safe interpreter; unknown functions raise `#NAME?`.
No arbitrary code execution. Resource limits should still be applied at the API layer.
