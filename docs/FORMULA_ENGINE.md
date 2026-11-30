# Formula Engine Contract

`app/services/formula_engine.py`. **No `eval`/`exec`.** Safe recursive-descent AST + interpreter.

## Coordinate system

Internal coordinates are **zero-based `(row, col)`**. External references are **1-based A1**.
`_coords_to_a1(row, col)` ↔ `_a1_to_coords(a1)`. `_num_to_col(col)` ↔ `_col_to_num(col)`. Verified matrix:
`A1=(0,0) B1=(0,1) Z1=(0,25) AA1=(0,26) AB1=(0,27) A2=(1,0) A10=(9,0) A100=(99,0) C3=(2,2) A3=(2,0)`.
**`=A1+A2` evaluated at row index 2, column index 0 is cell `A3`, NOT `C3`.** C3 = `(2,2)`.
Absolute `$A$1`/`$A1`/`A$1`, sheet `Sheet2!A1`, `'Sheet Name'!A1`, range `A1:B2`, `A:A`, `1:1`, `Sheet!A1:B2`.

## evaluate() vs set_formula() vs set_cell()  (EXPLICIT)

- `FormulaEngine.evaluate(formula, sheet, row, col) -> value | FormulaError`
  **PURE evaluation.** It does **not** store `formula` in the workbook; it does not require a
  prior `set_cell`/`set_formula`. It **does** update the in-memory dependency graph on this engine
  (`get_dependencies`/`get_dependents`) for tracking, and **never raises `FormulaError`** — it
  returns it. **Parser errors are also returned as `FormulaError`, not raised.** (Direct
  `FormulaParser.parse(...)` raises.) Current cell key = `Sheet!A1` = `_coords_to_a1(row,col)`.
- `Workbook.set_formula(sheet,row,col,formula)` **STATEFUL.** Stores `formula` in
  `workbook.formulas[sheet][(row,col)]`, writes the cell, records deps, evaluates immediately
  (errors returned/stored, not raised).
- `Workbook.set_cell(sheet,row,col,value)` **STATEFUL.** Stores a raw value. A `str` starting
  with `=` is treated as a formula (recorded in `formulas`); a non-formula value **clears** any
  formula at that cell.
- `Workbook.get_formula(sheet,row,col) -> str|None`. `Workbook.get_cell(...) -> raw`. 
  Use `engine.resolve_cell`/`resolve_range` for **evaluated** values.

**Recalculation requires stored formulas.** `evaluate(...)` alone does not make a cell recalc-able;
use `set_formula`/`set_cell`. `recalculate(changed)` **rebuilds the dependency graph from stored
workbook formulas first** (`_rebuild_dependencies`), so it works regardless of which engine
instance recorded them, then re-evaluates in topological order, **persists results to the
workbook**, and returns `{ "Sheet!A1": value, ... }`. Keys are `Sheet!A1`, **not tuples**.

## Dependency graph

`_dependency_graph: cell -> dependents`, `_reverse_deps: cell -> dependencies`. Keys `Sheet!A1`.
`_extract_references` normalizes `A1`→`Sheet!A1`, expands ranges. Updated on `evaluate`;
`_rebuild_dependencies` rebuilds from `workbook.formulas`. Deps removed when formula replaced or
cleared. Circular -> `#REF!`/`#CIRC!`. Transitive `_get_all_dependents`; `_topological_sort`.
Errors propagate; `IFERROR`/`IFNA` catch. Missing cells → empty; unknown sheet → `#REF!`;
unknown name/function → `#NAME?`. `recalculate` handles cycles by appending remaining.

See `tests/test_formula_validation.py`, `tests/test_formula_engine.py`, `docs/SPREADSHEET_LIMITS.md`.
