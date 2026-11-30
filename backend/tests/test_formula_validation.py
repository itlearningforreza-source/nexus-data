"""Formula Engine validation tests.

Tests for spreadsheet formula engine covering:
- Basic arithmetic operations
- Function evaluation against Excel reference
- Dependency tracking
- Circular reference detection
- Error propagation
- Named ranges
- Array/dynamic array behavior
"""
from __future__ import annotations

import math
import pytest
from datetime import date, datetime, timedelta

from app.services.formula_engine import (
    FormulaEngine, Workbook, FormulaParser, FormulaError,
    FormulaRegistry, FormulaContext
)


class TestFormulaArithmetic:
    """Test basic arithmetic operations."""

    def setup_method(self):
        self.wb = Workbook()
        self.engine = FormulaEngine(self.wb)
        self.sheet = "Sheet1"

    def test_addition(self):
        result = self.engine.evaluate("=1+2", self.sheet, 0, 0)
        assert result == 3

    def test_subtraction(self):
        result = self.engine.evaluate("=5-3", self.sheet, 0, 0)
        assert result == 2

    def test_multiplication(self):
        result = self.engine.evaluate("=4*3", self.sheet, 0, 0)
        assert result == 12

    def test_division(self):
        result = self.engine.evaluate("=10/2", self.sheet, 0, 0)
        assert result == 5

    def test_division_by_zero(self):
        result = self.engine.evaluate("=1/0", self.sheet, 0, 0)
        assert isinstance(result, FormulaError)
        assert result.error_type == "#DIV/0!"

    def test_exponentiation(self):
        result = self.engine.evaluate("=2^3", self.sheet, 0, 0)
        assert result == 8

    def test_unary_plus(self):
        result = self.engine.evaluate("=+5", self.sheet, 0, 0)
        assert result == 5

    def test_unary_minus(self):
        result = self.engine.evaluate("=-5", self.sheet, 0, 0)
        assert result == -5

    def test_percent(self):
        result = self.engine.evaluate("=50%", self.sheet, 0, 0)
        assert result == 0.5

    def test_string_concatenation(self):
        result = self.engine.evaluate('="Hello "&"World"', self.sheet, 0, 0)
        assert result == "Hello World"

    def test_comparison_operators(self):
        assert self.engine.evaluate("=1=1", self.sheet, 0, 0) is True
        assert self.engine.evaluate("=1<>2", self.sheet, 0, 0) is True
        assert self.engine.evaluate("=2>1", self.sheet, 0, 0) is True
        assert self.engine.evaluate("=1<2", self.sheet, 0, 0) is True
        assert self.engine.evaluate("=2>=2", self.sheet, 0, 0) is True
        assert self.engine.evaluate("=1<=2", self.sheet, 0, 0) is True

    def test_operator_precedence(self):
        # Multiplication before addition
        result = self.engine.evaluate("=1+2*3", self.sheet, 0, 0)
        assert result == 7
        # Parentheses override
        result = self.engine.evaluate("=(1+2)*3", self.sheet, 0, 0)
        assert result == 9


class TestFormulaCellReferences:
    """Test cell reference handling."""

    def setup_method(self):
        self.wb = Workbook()
        self.engine = FormulaEngine(self.wb)
        self.sheet = "Sheet1"

    def test_cell_reference(self):
        self.wb.set_cell(self.sheet, 0, 0, 42)
        result = self.engine.evaluate("=A1", self.sheet, 1, 0)
        assert result == 42

    def test_range_reference(self):
        self.wb.set_cell(self.sheet, 0, 0, 1)
        self.wb.set_cell(self.sheet, 1, 0, 2)
        self.wb.set_cell(self.sheet, 2, 0, 3)
        result = self.engine.evaluate("=SUM(A1:A3)", self.sheet, 3, 0)
        assert result == 6

    def test_relative_reference(self):
        self.wb.set_cell(self.sheet, 0, 0, 10)
        self.wb.set_cell(self.sheet, 1, 0, 20)
        # Formula in A3 references A1 (relative)
        result = self.engine.evaluate("=A1", self.sheet, 2, 0)
        assert result == 10

    def test_absolute_reference(self):
        self.wb.set_cell(self.sheet, 0, 0, 100)
        # Absolute reference
        result = self.engine.evaluate("=$A$1", self.sheet, 1, 0)
        assert result == 100

    def test_mixed_reference(self):
        self.wb.set_cell(self.sheet, 0, 0, 5)
        self.wb.set_cell(self.sheet, 0, 1, 10)
        # $A1 - absolute column, relative row
        result = self.engine.evaluate("=$A1", self.sheet, 1, 1)
        assert result == 5


class TestFormulaBasicFunctions:
    """Test basic spreadsheet functions against Excel reference."""

    def setup_method(self):
        self.wb = Workbook()
        self.engine = FormulaEngine(self.wb)
        self.sheet = "Sheet1"

    # SUM
    def test_sum_basic(self):
        self.wb.set_cell(self.sheet, 0, 0, 1)
        self.wb.set_cell(self.sheet, 1, 0, 2)
        self.wb.set_cell(self.sheet, 2, 0, 3)
        result = self.engine.evaluate("=SUM(A1:A3)", self.sheet, 3, 0)
        assert result == 6

    def test_sum_multiple_args(self):
        result = self.engine.evaluate("=SUM(1,2,3,4)", self.sheet, 0, 0)
        assert result == 10

    def test_sum_with_range_and_values(self):
        self.wb.set_cell(self.sheet, 0, 0, 10)
        result = self.engine.evaluate("=SUM(A1, 5)", self.sheet, 1, 0)
        assert result == 15

    # AVERAGE
    def test_average_basic(self):
        self.wb.set_cell(self.sheet, 0, 0, 10)
        self.wb.set_cell(self.sheet, 1, 0, 20)
        self.wb.set_cell(self.sheet, 2, 0, 30)
        result = self.engine.evaluate("=AVERAGE(A1:A3)", self.sheet, 3, 0)
        assert result == 20

    def test_average_empty_range(self):
        # Empty range should return DIV/0
        result = self.engine.evaluate("=AVERAGE()", self.sheet, 0, 0)
        assert isinstance(result, FormulaError)
        assert result.error_type == "#DIV/0!"

    # COUNT
    def test_count_numbers(self):
        self.wb.set_cell(self.sheet, 0, 0, 1)
        self.wb.set_cell(self.sheet, 1, 0, 2)
        self.wb.set_cell(self.sheet, 2, 0, "text")
        self.wb.set_cell(self.sheet, 3, 0, 4)
        result = self.engine.evaluate("=COUNT(A1:A4)", self.sheet, 4, 0)
        assert result == 3

    def test_counta_nonempty(self):
        self.wb.set_cell(self.sheet, 0, 0, 1)
        self.wb.set_cell(self.sheet, 1, 0, "text")
        self.wb.set_cell(self.sheet, 2, 0, None)
        result = self.engine.evaluate("=COUNTA(A1:A3)", self.sheet, 3, 0)
        assert result == 2

    # MIN/MAX
    def test_min_max(self):
        self.wb.set_cell(self.sheet, 0, 0, 5)
        self.wb.set_cell(self.sheet, 1, 0, 2)
        self.wb.set_cell(self.sheet, 2, 0, 8)
        self.wb.set_cell(self.sheet, 3, 0, 1)
        result_min = self.engine.evaluate("=MIN(A1:A4)", self.sheet, 4, 0)
        result_max = self.engine.evaluate("=MAX(A1:A4)", self.sheet, 5, 0)
        assert result_min == 1
        assert result_max == 8

    # IF
    def test_if_true(self):
        result = self.engine.evaluate('=IF(1>0,"yes","no")', self.sheet, 0, 0)
        assert result == "yes"

    def test_if_false(self):
        result = self.engine.evaluate('=IF(1<0,"yes","no")', self.sheet, 0, 0)
        assert result == "no"

    def test_if_with_cell_ref(self):
        self.wb.set_cell(self.sheet, 0, 0, 10)
        result = self.engine.evaluate('=IF(A1>5,"big","small")', self.sheet, 1, 0)
        assert result == "big"

    # IFERROR
    def test_iferror_catches_error(self):
        result = self.engine.evaluate('=IFERROR(1/0,"error caught")', self.sheet, 0, 0)
        assert result == "error caught"

    def test_iferror_returns_value_when_no_error(self):
        result = self.engine.evaluate('=IFERROR(1+1,"error")', self.sheet, 0, 0)
        assert result == 2

    # ROUND
    def test_round(self):
        result = self.engine.evaluate("=ROUND(3.14159, 2)", self.sheet, 0, 0)
        assert result == 3.14

    def test_roundup(self):
        result = self.engine.evaluate("=ROUNDUP(3.141, 2)", self.sheet, 0, 0)
        assert result == 3.15

    def test_rounddown(self):
        result = self.engine.evaluate("=ROUNDDOWN(3.149, 2)", self.sheet, 0, 0)
        assert result == 3.14

    # ABS
    def test_abs(self):
        result = self.engine.evaluate("=ABS(-5)", self.sheet, 0, 0)
        assert result == 5

    # SQRT
    def test_sqrt(self):
        result = self.engine.evaluate("=SQRT(16)", self.sheet, 0, 0)
        assert result == 4

    def test_sqrt_negative(self):
        result = self.engine.evaluate("=SQRT(-4)", self.sheet, 0, 0)
        assert isinstance(result, FormulaError)
        assert result.error_type == "#NUM!"

    # POWER
    def test_power(self):
        result = self.engine.evaluate("=POWER(2, 3)", self.sheet, 0, 0)
        assert result == 8

    # LOG/LN/LOG10
    def test_log(self):
        result = self.engine.evaluate("=LOG(100, 10)", self.sheet, 0, 0)
        assert result == 2

    def test_ln(self):
        result = self.engine.evaluate("=LN(2.718281828459045)", self.sheet, 0, 0)
        assert abs(result - 1.0) < 1e-10

    def test_log10(self):
        result = self.engine.evaluate("=LOG10(1000)", self.sheet, 0, 0)
        assert result == 3

    # EXP
    def test_exp(self):
        result = self.engine.evaluate("=EXP(1)", self.sheet, 0, 0)
        assert abs(result - math.e) < 1e-10

    # PI
    def test_pi(self):
        result = self.engine.evaluate("=PI()", self.sheet, 0, 0)
        assert abs(result - math.pi) < 1e-10

    # Text functions
    def test_text(self):
        result = self.engine.evaluate('=TEXT(1234.567,"#,##0.00")', self.sheet, 0, 0)
        # Just verify it returns a string
        assert isinstance(result, str)

    def test_concat(self):
        result = self.engine.evaluate('=CONCAT("A","B","C")', self.sheet, 0, 0)
        assert result == "ABC"

    def test_left_right_mid(self):
        assert self.engine.evaluate('=LEFT("hello",2)', self.sheet, 0, 0) == "he"
        assert self.engine.evaluate('=RIGHT("hello",2)', self.sheet, 0, 0) == "lo"
        assert self.engine.evaluate('=MID("hello",2,2)', self.sheet, 0, 0) == "el"

    def test_len(self):
        result = self.engine.evaluate('=LEN("hello")', self.sheet, 0, 0)
        assert result == 5

    def test_trim(self):
        result = self.engine.evaluate('=TRIM("  hello  ")', self.sheet, 0, 0)
        assert result == "hello"

    def test_upper_lower_proper(self):
        assert self.engine.evaluate('=UPPER("hello")', self.sheet, 0, 0) == "HELLO"
        assert self.engine.evaluate('=LOWER("HELLO")', self.sheet, 0, 0) == "hello"
        assert self.engine.evaluate('=PROPER("hello world")', self.sheet, 0, 0) == "Hello World"

    # Date functions
    def test_today(self):
        result = self.engine.evaluate("=TODAY()", self.sheet, 0, 0)
        assert isinstance(result, date)

    def test_now(self):
        result = self.engine.evaluate("=NOW()", self.sheet, 0, 0)
        assert isinstance(result, datetime)

    def test_date(self):
        result = self.engine.evaluate("=DATE(2024,1,15)", self.sheet, 0, 0)
        assert result == date(2024, 1, 15)

    def test_year_month_day(self):
        self.wb.set_cell(self.sheet, 0, 0, date(2024, 1, 15))
        assert self.engine.evaluate("=YEAR(A1)", self.sheet, 1, 0) == 2024
        assert self.engine.evaluate("=MONTH(A1)", self.sheet, 1, 0) == 1
        assert self.engine.evaluate("=DAY(A1)", self.sheet, 1, 0) == 15

    def test_eomonth(self):
        result = self.engine.evaluate("=EOMONTH(DATE(2024,1,15), 0)", self.sheet, 0, 0)
        assert result == date(2024, 1, 31)
        result = self.engine.evaluate("=EOMONTH(DATE(2024,1,15), 1)", self.sheet, 0, 0)
        assert result == date(2024, 2, 29)  # 2024 is leap year

    def test_weekday(self):
        # 2024-01-15 is Monday
        result = self.engine.evaluate("=WEEKDAY(DATE(2024,1,15), 2)", self.sheet, 0, 0)
        # System 2: 1=Mon, 7=Sun
        assert result == 1


class TestFormulaLookupFunctions:
    """Test lookup functions."""

    def setup_method(self):
        self.wb = Workbook()
        self.engine = FormulaEngine(self.wb)
        self.sheet = "Sheet1"

    def test_vlookup_exact(self):
        self.wb.set_cell(self.sheet, 0, 0, "A")
        self.wb.set_cell(self.sheet, 0, 1, 100)
        self.wb.set_cell(self.sheet, 1, 0, "B")
        self.wb.set_cell(self.sheet, 1, 1, 200)
        self.wb.set_cell(self.sheet, 2, 0, "C")
        self.wb.set_cell(self.sheet, 2, 1, 300)

        result = self.engine.evaluate('=VLOOKUP("B",A1:B3,2,FALSE)', self.sheet, 3, 0)
        assert result == 200

    def test_vlookup_not_found(self):
        self.wb.set_cell(self.sheet, 0, 0, "A")
        self.wb.set_cell(self.sheet, 0, 1, 100)
        result = self.engine.evaluate('=VLOOKUP("Z",A1:B1,2,FALSE)', self.sheet, 1, 0)
        assert isinstance(result, FormulaError)
        assert result.error_type == "#N/A"

    def test_hlookup(self):
        self.wb.set_cell(self.sheet, 0, 0, "A")
        self.wb.set_cell(self.sheet, 0, 1, "B")
        self.wb.set_cell(self.sheet, 1, 0, 100)
        self.wb.set_cell(self.sheet, 1, 1, 200)

        result = self.engine.evaluate('=HLOOKUP("B",A1:B2,2,FALSE)', self.sheet, 2, 0)
        assert result == 200

    def test_index(self):
        self.wb.set_cell(self.sheet, 0, 0, "A")
        self.wb.set_cell(self.sheet, 0, 1, "B")
        self.wb.set_cell(self.sheet, 1, 0, 100)
        self.wb.set_cell(self.sheet, 1, 1, 200)

        result = self.engine.evaluate("=INDEX(A1:B2,2,2)", self.sheet, 2, 0)
        assert result == 200

    def test_match_exact(self):
        self.wb.set_cell(self.sheet, 0, 0, "A")
        self.wb.set_cell(self.sheet, 1, 0, "B")
        self.wb.set_cell(self.sheet, 2, 0, "C")

        result = self.engine.evaluate('=MATCH("B",A1:A3,0)', self.sheet, 3, 0)
        assert result == 2


class TestFormulaStatisticalFunctions:
    """Test statistical functions."""

    def setup_method(self):
        self.wb = Workbook()
        self.engine = FormulaEngine(self.wb)
        self.sheet = "Sheet1"

    def test_countif(self):
        self.wb.set_cell(self.sheet, 0, 0, 1)
        self.wb.set_cell(self.sheet, 1, 0, 2)
        self.wb.set_cell(self.sheet, 2, 0, 1)
        self.wb.set_cell(self.sheet, 3, 0, 3)

        result = self.engine.evaluate("=COUNTIF(A1:A4,1)", self.sheet, 4, 0)
        assert result == 2

    def test_sumif(self):
        self.wb.set_cell(self.sheet, 0, 0, "A")
        self.wb.set_cell(self.sheet, 0, 1, 10)
        self.wb.set_cell(self.sheet, 1, 0, "B")
        self.wb.set_cell(self.sheet, 1, 1, 20)
        self.wb.set_cell(self.sheet, 2, 0, "A")
        self.wb.set_cell(self.sheet, 2, 1, 30)

        result = self.engine.evaluate('=SUMIF(A1:A3,"A",B1:B3)', self.sheet, 3, 0)
        assert result == 40  # 10 + 30

    def test_averageif(self):
        self.wb.set_cell(self.sheet, 0, 0, "A")
        self.wb.set_cell(self.sheet, 0, 1, 10)
        self.wb.set_cell(self.sheet, 1, 0, "B")
        self.wb.set_cell(self.sheet, 1, 1, 20)
        self.wb.set_cell(self.sheet, 2, 0, "A")
        self.wb.set_cell(self.sheet, 2, 1, 30)

        result = self.engine.evaluate('=AVERAGEIF(A1:A3,"A",B1:B3)', self.sheet, 3, 0)
        assert result == 20  # (10+30)/2

    def test_stdev(self):
        self.wb.set_cell(self.sheet, 0, 0, 10)
        self.wb.set_cell(self.sheet, 1, 0, 20)
        self.wb.set_cell(self.sheet, 2, 0, 30)
        self.wb.set_cell(self.sheet, 3, 0, 40)

        result = self.engine.evaluate("=STDEV(A1:A4)", self.sheet, 4, 0)
        # Sample stdev of 10,20,30,40 = 12.9099...
        assert abs(result - 12.9099) < 0.01

    def test_stdev_p(self):
        self.wb.set_cell(self.sheet, 0, 0, 10)
        self.wb.set_cell(self.sheet, 1, 0, 20)
        self.wb.set_cell(self.sheet, 2, 0, 30)
        self.wb.set_cell(self.sheet, 3, 0, 40)

        result = self.engine.evaluate("=STDEV.P(A1:A4)", self.sheet, 4, 0)
        # Population stdev = 11.1803...
        assert abs(result - 11.1803) < 0.01


class TestFormulaErrorPropagation:
    """Test error propagation in formulas."""

    def setup_method(self):
        self.wb = Workbook()
        self.engine = FormulaEngine(self.wb)
        self.sheet = "Sheet1"

    def test_error_propagates_in_arithmetic(self):
        self.wb.set_cell(self.sheet, 0, 0, 10)
        # A2 has DIV/0 error
        self.wb.set_cell(self.sheet, 1, 0, FormulaError("#DIV/0!"))
        # A3 = A1 + A2 should propagate error
        result = self.engine.evaluate("=A1+A2", self.sheet, 2, 0)
        assert isinstance(result, FormulaError)
        assert result.error_type == "#DIV/0!"

    def test_error_in_function_args(self):
        result = self.engine.evaluate("=SUM(1, 2, 3/0)", self.sheet, 0, 0)
        assert isinstance(result, FormulaError)
        assert result.error_type == "#DIV/0!"

    def test_na_error_propagates(self):
        self.wb.set_cell(self.sheet, 0, 0, FormulaError("#N/A"))
        result = self.engine.evaluate("=A1+5", self.sheet, 1, 0)
        assert isinstance(result, FormulaError)
        assert result.error_type == "#N/A"

    def test_ref_error(self):
        result = self.engine.evaluate('=INDIRECT("A1")', self.sheet, 0, 0)
        # Invalid reference
        assert isinstance(result, FormulaError)


class TestFormulaCircularReference:
    """Test circular reference detection."""

    def setup_method(self):
        self.wb = Workbook()
        self.engine = FormulaEngine(self.wb)
        self.sheet = "Sheet1"

    def test_direct_circular(self):
        # A1 = B1, B1 = A1
        self.wb.set_cell(self.sheet, 0, 0, "=B1")
        self.wb.set_cell(self.sheet, 1, 0, "=A1")

        result = self.engine.evaluate("=A1", self.sheet, 0, 0)
        assert isinstance(result, FormulaError)
        assert result.error_type == "#REF!"

    def test_indirect_circular(self):
        # A1 = B1, B1 = C1, C1 = A1
        self.wb.set_cell(self.sheet, 0, 0, "=B1")
        self.wb.set_cell(self.sheet, 1, 0, "=C1")
        self.wb.set_cell(self.sheet, 2, 0, "=A1")

        result = self.engine.evaluate("=A1", self.sheet, 0, 0)
        assert isinstance(result, FormulaError)
        assert result.error_type == "#REF!"

    def test_self_reference(self):
        self.wb.set_cell(self.sheet, 0, 0, "=A1+1")
        result = self.engine.evaluate("=A1", self.sheet, 0, 0)
        assert isinstance(result, FormulaError)
        assert result.error_type == "#REF!"


class TestFormulaDependencyTracking:
    """Test dependency graph and recalculation."""

    def setup_method(self):
        self.wb = Workbook()
        self.engine = FormulaEngine(self.wb)
        self.sheet = "Sheet1"

    def test_dependency_extraction(self):
        self.wb.set_cell(self.sheet, 0, 0, 10)
        self.wb.set_cell(self.sheet, 1, 0, 20)
        result = self.engine.evaluate("=A1+A2", self.sheet, 2, 0)
        assert result == 30

        # Check dependencies
        deps = self.engine.get_dependencies("Sheet1!A3")
        assert "Sheet1!A1" in deps
        assert "Sheet1!A2" in deps

    def test_dependents_tracking(self):
        self.wb.set_cell(self.sheet, 0, 0, 10)
        self.wb.set_cell(self.sheet, 1, 0, 20)
        self.engine.evaluate("=A1+A2", self.sheet, 2, 0)  # (2,0) == A3
        self.engine.evaluate("=A1*2", self.sheet, 3, 0)   # (3,0) == A4

        dependents = self.engine.get_dependents("Sheet1!A1")
        assert "Sheet1!A3" in dependents
        assert "Sheet1!A4" in dependents

    def test_recalculation_on_change(self):
        self.wb.set_cell(self.sheet, 0, 0, 10)
        self.wb.set_cell(self.sheet, 1, 0, 20)
        # set_formula is the stateful API: it stores the formula so it can recalc.
        self.wb.set_formula(self.sheet, 2, 0, "=A1+A2")  # (2,0) == A3

        # Change A1
        self.wb.set_cell(self.sheet, 0, 0, 15)
        # Recalculate dependents
        recalc = self.engine.recalculate([("Sheet1", 0, 0)])
        assert "Sheet1!A3" in recalc  # (2,0) == A3
        assert recalc["Sheet1!A3"] == 35  # 15 + 20


class TestFormulaNamedRanges:
    """Test named range functionality."""

    def setup_method(self):
        self.wb = Workbook()
        self.engine = FormulaEngine(self.wb)
        self.sheet = "Sheet1"

    def test_create_named_range(self):
        self.wb.set_cell(self.sheet, 0, 0, 10)
        self.wb.set_cell(self.sheet, 1, 0, 20)
        self.wb.set_cell(self.sheet, 2, 0, 30)

        self.engine.create_named_range("MyRange", self.sheet, 0, 0, 2, 0)
        named = self.engine.list_named_ranges()
        assert "MyRange" in named
        assert named["MyRange"] == "Sheet1!A1:A3"

    def test_named_range_in_formula(self):
        self.wb.set_cell(self.sheet, 0, 0, 10)
        self.wb.set_cell(self.sheet, 1, 0, 20)
        self.wb.set_cell(self.sheet, 2, 0, 30)

        self.engine.create_named_range("MyRange", self.sheet, 0, 0, 2, 0)
        result = self.engine.evaluate("=SUM(MyRange)", self.sheet, 3, 0)
        assert result == 60


class TestFormulaArrayBehavior:
    """Test dynamic array / spill behavior."""

    def setup_method(self):
        self.wb = Workbook()
        self.engine = FormulaEngine(self.wb)
        self.sheet = "Sheet1"

    def test_array_literal(self):
        # Test {1,2,3} array literal
        result = self.engine.evaluate("=SUM({1,2,3})", self.sheet, 0, 0)
        assert result == 6

    def test_range_operations(self):
        self.wb.set_cell(self.sheet, 0, 0, 1)
        self.wb.set_cell(self.sheet, 1, 0, 2)
        self.wb.set_cell(self.sheet, 2, 0, 3)
        # A1:A3 * 2 should produce array
        result = self.engine.evaluate("=A1:A3*2", self.sheet, 0, 0)
        # In this engine, range ops return arrays
        assert isinstance(result, list)


class TestFormulaParser:
    """Test formula parser directly."""

    def test_parse_simple(self):
        parser = FormulaParser()
        ast = parser.parse("=1+2")
        assert ast.type.name == "OPERATOR"
        assert ast.value == "+"

    def test_parse_function(self):
        parser = FormulaParser()
        ast = parser.parse("=SUM(A1,A2)")
        assert ast.type.name == "FUNCTION"
        assert ast.value == "SUM"
        assert len(ast.children) == 2

    def test_parse_parentheses(self):
        parser = FormulaParser()
        ast = parser.parse("=(1+2)*3")
        assert ast.type.name == "OPERATOR"
        assert ast.value == "*"

    def test_parse_string(self):
        parser = FormulaParser()
        ast = parser.parse('="hello world"')
        assert ast.type.name == "STRING"
        assert ast.value == "hello world"

    def test_parse_number(self):
        parser = FormulaParser()
        ast = parser.parse("=3.14159")
        assert ast.type.name == "NUMBER"
        assert ast.value == 3.14159

    def test_parse_boolean(self):
        parser = FormulaParser()
        ast = parser.parse("=TRUE")
        assert ast.type.name == "BOOLEAN"
        assert ast.value is True

        ast = parser.parse("=FALSE")
        assert ast.type.name == "BOOLEAN"
        assert ast.value is False

    def test_parse_error_cases(self):
        parser = FormulaParser()
        # Missing closing paren
        with pytest.raises(FormulaError, match="parenthesis"):
            parser.parse("=(1+2")

        # Unknown function
        with pytest.raises(FormulaError, match="Unknown function"):
            parser.parse("=UNKNOWN_FUNC()")

        # Invalid token
        with pytest.raises(FormulaError, match="Unexpected character"):
            parser.parse("=1@2")


class TestFormulaRegistry:
    """Test function registry."""

    def test_registry_contains_expected_functions(self):
        functions = FormulaRegistry.FUNCTIONS
        # Check key functions exist
        expected = ["SUM", "AVERAGE", "COUNT", "IF", "VLOOKUP", "INDEX", "MATCH",
                    "ROUND", "ABS", "SQRT", "POWER", "LOG", "LN", "EXP", "PI",
                    "LEFT", "RIGHT", "MID", "LEN", "TRIM", "CONCAT",
                    "TODAY", "NOW", "DATE", "YEAR", "MONTH", "DAY",
                    "WEEKDAY", "EOMONTH",
                    "COUNTIF", "SUMIF", "AVERAGEIF",
                    "MIN", "MAX", "STDEV", "STDEV.P"]
        for func in expected:
            assert func in functions, f"Missing function: {func}"

    def test_function_metadata(self):
        sum_func = FormulaRegistry.FUNCTIONS["SUM"]
        assert sum_func.min_args == 1
        assert sum_func.variadic is True
        assert "Math" in sum_func.categories

        iferror_func = FormulaRegistry.FUNCTIONS["IFERROR"]
        assert iferror_func.min_args == 2
        assert iferror_func.max_args == 2


class TestFormulaEdgeCases:
    """Test edge cases and error conditions."""

    def setup_method(self):
        self.wb = Workbook()
        self.engine = FormulaEngine(self.wb)
        self.sheet = "Sheet1"

    def test_empty_string_concatenation(self):
        result = self.engine.evaluate('=""&"hello"', self.sheet, 0, 0)
        assert result == "hello"

    def test_large_numbers(self):
        result = self.engine.evaluate("=1e10+1e10", self.sheet, 0, 0)
        assert result == 2e10

    def test_very_small_numbers(self):
        result = self.engine.evaluate("=1e-10+1e-10", self.sheet, 0, 0)
        assert result == 2e-10

    def test_nested_functions(self):
        result = self.engine.evaluate("=ROUND(SQRT(16), 0)", self.sheet, 0, 0)
        assert result == 4

    def test_deep_nesting(self):
        result = self.engine.evaluate('=IF(IF(1>0,TRUE,FALSE),"yes","no")', self.sheet, 0, 0)
        assert result == "yes"

    def test_sheet_name_in_reference(self):
        # Create second sheet
        self.wb._create_sheet("Sheet2")
        self.wb.set_cell("Sheet2", 0, 0, 999)
        result = self.engine.evaluate("=Sheet2!A1", self.sheet, 0, 0)
        assert result == 999

    def test_column_references(self):
        self.wb.set_cell(self.sheet, 0, 0, 1)
        self.wb.set_cell(self.sheet, 1, 0, 2)
        self.wb.set_cell(self.sheet, 2, 0, 3)
        # Full column reference A:A
        result = self.engine.evaluate("=SUM(A:A)", self.sheet, 3, 0)
        assert result == 6

    def test_row_references(self):
        self.wb.set_cell(self.sheet, 0, 0, 1)
        self.wb.set_cell(self.sheet, 0, 1, 2)
        self.wb.set_cell(self.sheet, 0, 2, 3)
        result = self.engine.evaluate("=SUM(1:1)", self.sheet, 0, 3)
        assert result == 6


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
