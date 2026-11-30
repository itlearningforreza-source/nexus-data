"""Regression tests: coordinate correctness, formula persistence, dependency graph.

Complements tests/test_formula_validation.py. Does NOT weaken anything.
"""
from __future__ import annotations

import pytest

from app.services.formula_engine import (
    FormulaEngine, Workbook, FormulaError, FormulaParser,
    _coords_to_a1, _a1_to_coords, _num_to_col, _col_to_num,
)


# ── coordinate matrix (zero-based internal, A1 external) ───────────────────
@pytest.mark.parametrize("row,col,a1", [
    (0, 0, "A1"), (0, 1, "B1"), (0, 25, "Z1"), (0, 26, "AA1"), (0, 27, "AB1"),
    (1, 0, "A2"), (9, 0, "A10"), (99, 0, "A100"), (2, 2, "C3"), (2, 0, "A3"), (0, 2, "C1"),
])
def test_coords_roundtrip(row, col, a1):
    assert _coords_to_a1(row, col) == a1
    assert _a1_to_coords(a1) == (row, col)


@pytest.mark.parametrize("ref", ["$A$1", "$A1", "A$1", "$AA$10", "$AB1"])
def test_absolute_reference_forms(ref):
    bare = ref.replace("$", "")
    assert _a1_to_coords(ref) == _a1_to_coords(bare)


@pytest.mark.parametrize("n,s", [(0, "A"), (1, "B"), (25, "Z"), (26, "AA"), (27, "AB"), (51, "AZ"), (52, "BA"), (701, "ZZ"), (702, "AAA")])
def test_num_to_col(n, s):
    assert _num_to_col(n) == s
    assert _col_to_num(s) == n


def test_A1_plus_A2_at_row2_col0_is_A3():
    wb = Workbook(); e = wb.engine
    wb.set_cell("Sheet1", 0, 0, 1); wb.set_cell("Sheet1", 1, 0, 2)
    assert e.evaluate("=A1+A2", "Sheet1", 2, 0) == 3
    assert _coords_to_a1(2, 0) == "A3"
    assert "Sheet1!A3" in e.get_dependencies("Sheet1!A3") or e.get_dependencies("Sheet1!A3") == {"Sheet1!A1", "Sheet1!A2"}


# ── formula persistence contract ───────────────────────────────────────────
def test_evaluate_is_pure_and_does_not_store_formula():
    wb = Workbook(); e = wb.engine
    wb.set_cell("Sheet1", 0, 0, 1); wb.set_cell("Sheet1", 1, 0, 2)
    assert e.evaluate("=A1+A2", "Sheet1", 2, 0) == 3
    assert wb.get_formula("Sheet1", 2, 0) is None        # evaluate() does not store
    assert wb.get_cell("Sheet1", 2, 0) is None


def test_set_formula_stores_and_set_cell_stores_formula_string():
    wb = Workbook()
    wb.set_formula("Sheet1", 2, 0, "=A1+A2")
    assert wb.get_formula("Sheet1", 2, 0) == "=A1+A2"
    wb2 = Workbook(); wb2.set_cell("Sheet1", 0, 0, "=B1")
    assert wb2.get_formula("Sheet1", 0, 0) == "=B1"      # '=' string treated as formula


def test_set_cell_non_formula_clears_formula():
    wb = Workbook(); wb.set_formula("Sheet1", 0, 0, "=1+1")
    wb.set_cell("Sheet1", 0, 0, 5)
    assert wb.get_formula("Sheet1", 0, 0) is None
    assert wb.get_cell("Sheet1", 0, 0) == 5


# ── dependency graph correctness ───────────────────────────────────────────
def test_dependency_update_after_formula_change():
    wb = Workbook(); e = wb.engine
    wb.set_cell("Sheet1", 0, 0, 1); wb.set_cell("Sheet1", 1, 0, 2); wb.set_cell("Sheet1", 2, 0, 3)
    wb.set_formula("Sheet1", 3, 0, "=A1+A2")
    assert e.get_dependencies("Sheet1!A4") == {"Sheet1!A1", "Sheet1!A2"}
    wb.set_formula("Sheet1", 3, 0, "=A3*2")               # replace formula
    deps = e.get_dependencies("Sheet1!A4")
    assert "Sheet1!A3" in deps
    assert "Sheet1!A1" not in deps and "Sheet1!A2" not in deps
    assert "Sheet1!A4" in e.get_dependents("Sheet1!A3")


def test_dependency_removed_after_formula_deletion():
    wb = Workbook(); e = wb.engine
    wb.set_cell("Sheet1", 0, 0, 1)
    wb.set_formula("Sheet1", 1, 0, "=A1+1")
    assert "Sheet1!A2" in e.get_dependents("Sheet1!A1")
    wb.set_cell("Sheet1", 1, 0, 9)                         # clear formula
    e._rebuild_dependencies()
    assert "Sheet1!A2" not in e.get_dependents("Sheet1!A1")


def test_transitive_dependents():
    wb = Workbook(); e = wb.engine
    wb.set_cell("Sheet1", 0, 0, 1)
    wb.set_formula("Sheet1", 1, 0, "=A1+1")   # A2
    wb.set_formula("Sheet1", 2, 0, "=A2+1")   # A3
    wb.set_formula("Sheet1", 3, 0, "=A3+1")   # A4
    wb.set_cell("Sheet1", 0, 0, 10)
    recalc = e.recalculate([("Sheet1", 0, 0)])
    assert recalc.get("Sheet1!A2") == 11 and recalc.get("Sheet1!A3") == 12 and recalc.get("Sheet1!A4") == 13
    assert wb.get_cell("Sheet1", 3, 0) == 13


def test_recalculation_order_multiple_dependents():
    wb = Workbook(); e = wb.engine
    wb.set_cell("Sheet1", 0, 0, 1)
    wb.set_formula("Sheet1", 1, 0, "=A1*2")   # A2
    wb.set_formula("Sheet1", 2, 0, "=A1+10")  # A3
    wb.set_cell("Sheet1", 0, 0, 5)
    recalc = e.recalculate([("Sheet1", 0, 0)])
    assert recalc["Sheet1!A2"] == 10 and recalc["Sheet1!A3"] == 15


def test_recalculate_rebuilds_graph_from_stored_formulas_across_engines():
    wb = Workbook()
    wb.set_cell("Sheet1", 0, 0, 1); wb.set_cell("Sheet1", 1, 0, 2)
    other = FormulaEngine(wb)                       # fresh engine, empty graph
    wb.set_formula("Sheet1", 2, 0, "=A1+A2")        # stored on wb.formulas (via wb.engine)
    wb.set_cell("Sheet1", 0, 0, 15)
    recalc = other.recalculate([("Sheet1", 0, 0)])  # 'other' must rebuild from stored formulas
    assert recalc.get("Sheet1!A3") == 17  # A1=15 + A2=2


def test_circular_detection_direct_indirect_self():
    wb = Workbook(); e = wb.engine
    wb.set_cell("Sheet1", 0, 0, "=B1"); wb.set_cell("Sheet1", 1, 0, "=A1")
    assert isinstance(e.evaluate("=A1", "Sheet1", 0, 0), FormulaError)
    wb2 = Workbook(); wb2.set_cell("Sheet1", 0, 0, "=A1+1")
    r = wb2.engine.evaluate("=A1", "Sheet1", 0, 0)
    assert isinstance(r, FormulaError) and r.error_type == "#REF!"


def test_invalid_formula_controlled_error():
    e = FormulaEngine(Workbook())
    assert isinstance(e.evaluate("=1/0", "Sheet1", 0, 0), FormulaError)
    assert isinstance(e.evaluate("=SUM(1,2,3/0)", "Sheet1", 0, 0), FormulaError)
    assert isinstance(e.evaluate("=NOPE(1)", "Sheet1", 0, 0), FormulaError)
    with pytest.raises(FormulaError):
        FormulaParser().parse("=(1+2")
    assert isinstance(e.evaluate("=#REF!", "Sheet1", 0, 0), FormulaError)
    assert e.evaluate("=IFERROR(1/0,7)", "Sheet1", 0, 0) == 7


def test_missing_cell_treated_empty():
    e = FormulaEngine(Workbook())
    assert e.evaluate("=Z99+1", "Sheet1", 0, 0) == 1
    assert e.evaluate("=SUM(A1:A100)", "Sheet1", 0, 0) == 0


def test_unknown_sheet_ref_error():
    e = FormulaEngine(Workbook())
    r = e.evaluate("=NoSheet!A1+1", "Sheet1", 0, 0)
    assert isinstance(r, FormulaError)
