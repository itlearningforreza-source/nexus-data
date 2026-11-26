# Spreadsheet Limits

The spreadsheet module (`app/services/formula_engine.py`, `app/api/endpoints/spreadsheet.py`, `frontend/src/components/dataset/Spreadsheet.tsx`) supports a subset of Excel/LibreOffice semantics.

> Status: implemented (formula engine + UI) but coverage limited (see [docs/REMAINING_WORK.md](REMAINING_WORK.md)).

## Implemented formulas

See `formula_engine.py` — priority subset:

`SUM, AVERAGE, COUNT, COUNTA, MIN, MAX, IF, IFS, AND, OR, NOT, IFERROR, SUMIF, SUMIFS, COUNTIF, COUNTIFS, AVERAGEIF, VLOOKUP, XLOOKUP, INDEX, MATCH, FILTER, SORT, UNIQUE, SEQUENCE, ROUND, ABS, SQRT, POWER, LOG, EXP, DATE, YEAR, MONTH, DAY, TODAY, TEXT, CONCAT, LEFT, RIGHT, MID, LEN, TRIM`

## Known behavioral differences (not documented as Excel-compatible)

- `VLOOKUP` is approximate-match by default (Excel default); exact mode is opt-in.
- `DATE` returns serial numbers in some contexts vs dates elsewhere — reconcile via `TEXT`/`DATEVALUE`.
- `TODAY` is evaluated at read time (no recalculation until requested).
- Floating-point: `round` uses banker's rounding in some cases (Excel uses half-up).
- Array functions (`FILTER`, `SORT`, `UNIQUE`) require dynamic-array semantics — chained operations return flattened results.

## Planned (Tracked)

- Validation tests against LibreOffice/Excel reference implementations where feasible.
- `SPREADSHEET_LIMITS.md` will track all gaps when expanded.

## Limits

- Workbooks are stored as JSON cell matrices in the DB (`notebook`-style) — not the XLSX container format.
- No macro support, external references, or named formula scoping.
