"""Spreadsheet formula engine.

A small, dependency-free, Excel-compatible formula engine.

Security: formulas are parsed into an AST and evaluated by a recursive
interpreter. ``eval``/``exec`` are NEVER used. Unknown functions raise
``#NAME?``; malformed input raises ``FormulaError``.

Evaluation returns ``FormulaError`` instances as values (never raises them
out of ``FormulaEngine.evaluate``); parser errors raise ``FormulaError``.
"""
from __future__ import annotations

import math
import re
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import Enum
from typing import Any, Callable, Optional

try:  # NumPy is used only for a few numeric helpers; keep a soft fallback.
    import numpy as np
except Exception:  # pragma: no cover
    np = None  # type: ignore


class FormulaError(Exception):
    """Formula evaluation error with Excel-compatible error values."""
    ERROR_VALUES = {
        "#DIV/0!": "Division by zero",
        "#N/A": "Value not available",
        "#NAME?": "Unrecognized name",
        "#NULL!": "Null intersection",
        "#NUM!": "Numeric value error",
        "#REF!": "Invalid cell reference",
        "#VALUE!": "Wrong type of argument",
        "#CALC!": "Calculation error",
        "#SPILL!": "Spill range blocked",
        "#CIRC!": "Circular reference",
    }

    def __init__(self, error_type: str, message: str = ""):
        self.error_type = error_type
        self.message = message or self.ERROR_VALUES.get(error_type, "Unknown error")
        super().__init__(f"{error_type}: {self.message}")

    def to_value(self) -> str:
        return self.error_type


class NodeType(Enum):
    NUMBER = "number"
    STRING = "string"
    BOOLEAN = "boolean"
    REFERENCE = "reference"
    RANGE = "range"
    FUNCTION = "function"
    OPERATOR = "operator"
    PARENTHESIS = "parenthesis"
    ARRAY = "array"


# ── numeric / text coercion helpers ────────────────────────────────────────
_NUMERIC_RE = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")


def _to_number(value: Any) -> float:
    """Strict numeric coercion for arithmetic; raises FormulaError."""
    if isinstance(value, FormulaError):
        raise value
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            raise FormulaError("#NUM!", "Non-finite number")
        return float(value)
    if value is None:
        return 0.0
    if isinstance(value, str):
        s = value.strip()
        if s == "":
            return 0.0
        if _NUMERIC_RE.match(s):
            try:
                return float(s)
            except ValueError:
                pass
        raise FormulaError("#VALUE!", f"Cannot convert '{value}' to number")
    if isinstance(value, (date, datetime)):
        return float(_date_to_serial(value))
    raise FormulaError("#VALUE!", f"Cannot convert {type(value).__name__} to number")


def _to_number_lenient(value: Any) -> float:
    """Lenient numeric coercion for aggregate functions; non-numeric -> skipped by caller."""
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return 0.0
        return float(value)
    if isinstance(value, str):
        s = value.strip()
        if s and _NUMERIC_RE.match(s):
            try:
                return float(s)
            except ValueError:
                return 0.0
        return 0.0
    if isinstance(value, (date, datetime)):
        return float(_date_to_serial(value))
    return 0.0


def _to_text(value: Any) -> str:
    if isinstance(value, FormulaError):
        return value.to_value()
    if value is None:
        return ""
    if value is True:
        return "TRUE"
    if value is False:
        return "FALSE"
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, float):
        if value == int(value) and abs(value) < 1e15:
            return str(int(value))
        return repr(value)
    return str(value)


def _to_logical(value: Any) -> bool:
    if isinstance(value, FormulaError):
        raise value
    if value is True:
        return True
    if value is False or value is None:
        return False
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        if value.strip().upper() == "TRUE":
            return True
        if value.strip().upper() == "FALSE":
            return False
        raise FormulaError("#VALUE!", f"Cannot convert '{value}' to boolean")
    return bool(value)


def _flatten(values: Any) -> list[Any]:
    """Flatten nested lists into a 1-D list (ranges become 2-D lists)."""
    out: list[Any] = []
    if isinstance(values, list):
        for v in values:
            out.extend(_flatten(v))
    else:
        out.append(values)
    return out


def _numeric_values(values: Any) -> list[float]:
    """Numeric values from a (possibly nested) list; skip non-numeric/empty/None.

    Propagates FormulaError encountered inside ranges.
    """
    out: list[float] = []
    for v in _flatten(values):
        if isinstance(v, FormulaError):
            raise v
        if v is None or v == "":
            continue
        if isinstance(v, bool):
            out.append(1.0 if v else 0.0)
            continue
        if isinstance(v, (int, float)):
            if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                continue
            out.append(float(v))
            continue
        if isinstance(v, str):
            s = v.strip()
            if s and _NUMERIC_RE.match(s):
                try:
                    out.append(float(s))
                except ValueError:
                    pass
            continue
        if isinstance(v, (date, datetime)):
            out.append(float(_date_to_serial(v)))
    return out


def _date_to_serial(d: date) -> int:
    if isinstance(d, datetime):
        d = d.date()
    epoch = date(1899, 12, 30)
    return (d - epoch).days


def _serial_to_date(serial: float) -> date:
    return date(1899, 12, 30) + timedelta(days=int(serial))


def _to_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if isinstance(value, bool):
        raise FormulaError("#VALUE!", "Cannot convert boolean to date")
    if isinstance(value, (int, float)):
        return datetime.combine(_serial_to_date(value), datetime.min.time())
    if isinstance(value, str):
        s = value.strip()
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(s, fmt)
            except ValueError:
                continue
        raise FormulaError("#VALUE!", f"Cannot convert '{value}' to date")
    raise FormulaError("#VALUE!", "Cannot convert to date")


def _match_criteria(value: Any, criteria: Any) -> bool:
    """Excel-style criteria matching: number, string, `=x`, `<>x`, `>x`, `<x`,
    `>=x`, `<=x`, wildcards `*`/`?`, case-insensitive."""
    if isinstance(value, FormulaError):
        return False
    if isinstance(criteria, str):
        s = criteria.strip()
        op = None
        rest = s
        for sym in (">=", "<=", "<>", "=", ">", "<"):
            if s.startswith(sym):
                op = sym
                rest = s[len(sym):]
                break
        if op is None and ("*" in s or "?" in s):
            return _wildcard_match(_to_text(value).upper(), s.upper())
        # numeric compare if rest numeric and value numeric
        rest_stripped = rest.strip()
        if _NUMERIC_RE.match(rest_stripped):
            try:
                cnum = float(rest_stripped)
            except ValueError:
                cnum = None
            if cnum is not None and isinstance(value, (int, float)) and not isinstance(value, bool):
                vnum = float(value)
                if op in (None, "="):
                    return vnum == cnum
                if op == "<>":
                    return vnum != cnum
                if op == ">":
                    return vnum > cnum
                if op == "<":
                    return vnum < cnum
                if op == ">=":
                    return vnum >= cnum
                if op == "<=":
                    return vnum <= cnum
        # string compare
        vt = _to_text(value).strip().upper()
        rt = rest_stripped.upper()
        if op in (None, "="):
            if "*" in rt or "?" in rt:
                return _wildcard_match(vt, rt)
            return vt == rt
        if op == "<>":
            return vt != rt
        if op == ">":
            return vt > rt
        if op == "<":
            return vt < rt
        if op == ">=":
            return vt >= rt
        if op == "<=":
            return vt <= rt
        return False
    # numeric / bool criteria
    if isinstance(value, bool) and isinstance(criteria, bool):
        return value == criteria
    if isinstance(value, (int, float)) and isinstance(criteria, (int, float)):
        return float(value) == float(criteria)
    return _to_text(value).strip().upper() == _to_text(criteria).strip().upper()


def _wildcard_match(text: str, pattern: str) -> bool:
    regex = re.escape(pattern).replace(r"\*", ".*").replace(r"\?", ".")
    return re.fullmatch(regex, text) is not None


def _values_equal(a: Any, b: Any) -> bool:
    if isinstance(a, FormulaError) or isinstance(b, FormulaError):
        return False
    if isinstance(a, (int, float)) and not isinstance(a, bool) and isinstance(b, (int, float)) and not isinstance(b, bool):
        return float(a) == float(b)
    if isinstance(a, bool) and isinstance(b, bool):
        return a == b
    return _to_text(a).strip().upper() == _to_text(b).strip().upper()


# ── AST ────────────────────────────────────────────────────────────────────
@dataclass
class ASTNode:
    type: NodeType
    value: Any = None
    children: list['ASTNode'] = field(default_factory=list)
    token_start: int = 0
    token_end: int = 0

    def evaluate(self, context: 'FormulaContext') -> Any:
        t = self.type
        if t == NodeType.NUMBER:
            return self.value
        if t == NodeType.STRING:
            return self.value
        if t == NodeType.BOOLEAN:
            return self.value
        if t == NodeType.REFERENCE:
            return context.get_cell(self.value)
        if t == NodeType.RANGE:
            return context.get_range(self.value)
        if t == NodeType.ARRAY:
            return [child.evaluate(context) for child in self.children]
        if t == NodeType.FUNCTION:
            return self._evaluate_function(context)
        if t == NodeType.OPERATOR:
            return self._evaluate_operator(context)
        if t == NodeType.PARENTHESIS:
            if len(self.children) == 1:
                return self.children[0].evaluate(context)
            raise FormulaError("#VALUE!", "Invalid parenthesis")
        raise FormulaError("#VALUE!", f"Unknown node type: {t}")

    def _evaluate_function(self, context: 'FormulaContext') -> Any:
        func_name = self.value.upper()
        if func_name not in FormulaRegistry.FUNCTIONS:
            raise FormulaError("#NAME?", f"Unknown function: {func_name}")
        func = FormulaRegistry.FUNCTIONS[func_name]
        args: list[Any] = []
        for child in self.children:
            if func_name in ("IFERROR", "IFNA"):
                try:
                    args.append(child.evaluate(context))
                except FormulaError as e:
                    args.append(e)
            else:
                args.append(child.evaluate(context))
        func.validate_args(args)
        try:
            return func.handler(*args, context=context)
        except FormulaError:
            raise
        except ZeroDivisionError:
            raise FormulaError("#DIV/0!")
        except (ValueError, TypeError) as e:
            raise FormulaError("#VALUE!", str(e))
        except Exception as e:  # noqa: BLE001
            raise FormulaError("#CALC!", str(e))

    def _evaluate_operator(self, context: 'FormulaContext') -> Any:
        op = self.value
        if len(self.children) == 1:
            operand = self.children[0].evaluate(context)
            if isinstance(operand, FormulaError):
                return operand
            if op == '-':
                return -_to_number(operand)
            if op == '+':
                return _to_number(operand)
            if op == '%':
                return _to_number(operand) / 100.0
            raise FormulaError("#VALUE!", f"Unknown unary operator: {op}")
        if len(self.children) == 2:
            left = self.children[0].evaluate(context)
            right = self.children[1].evaluate(context)
            # error propagation
            if isinstance(left, FormulaError):
                return left
            if isinstance(right, FormulaError):
                return right
            # array broadcasting
            if isinstance(left, list) or isinstance(right, list):
                lflat = _flatten(left)
                rflat = _flatten(right)
                if isinstance(left, list) and isinstance(right, list):
                    n = max(len(lflat), len(rflat))
                    if len(lflat) == 0 or len(rflat) == 0:
                        return FormulaError("#VALUE!", "Empty range")
                    return [_binary_op(lflat[i % len(lflat)], rflat[i % len(rflat)], op) for i in range(n)]
                if isinstance(left, list):
                    return [_binary_op(v, right, op) for v in lflat]
                return [_binary_op(left, v, op) for v in rflat]
            return _binary_op(left, right, op)
        raise FormulaError("#VALUE!", f"Invalid operator: {op}")


def _binary_op(left: Any, right: Any, op: str) -> Any:
    if isinstance(left, FormulaError):
        return left
    if isinstance(right, FormulaError):
        return right
    if op == '&':
        return _to_text(left) + _to_text(right)
    if op in ('=', '<>', '<', '>', '<=', '>='):
        # Excel comparison semantics
        if isinstance(left, bool) and isinstance(right, bool):
            l: Any = left
            r: Any = right
        elif isinstance(left, (int, float)) and not isinstance(left, bool) and isinstance(right, (int, float)) and not isinstance(right, bool):
            l = float(left)
            r = float(right)
        else:
            ls = _to_text(left)
            rs = _to_text(right)
            # numeric-vs-numeric strings
            if _NUMERIC_RE.match(ls.strip()) and _NUMERIC_RE.match(rs.strip()):
                l = float(ls)
                r = float(rs)
            else:
                l = ls.upper()
                r = rs.upper()
        if op == '=':
            return l == r
        if op == '<>':
            return l != r
        if op == '<':
            return l < r
        if op == '>':
            return l > r
        if op == '<=':
            return l <= r
        if op == '>=':
            return l >= r
    lnum = _to_number(left)
    rnum = _to_number(right)
    if op == '+':
        return lnum + rnum
    if op == '-':
        return lnum - rnum
    if op == '*':
        return lnum * rnum
    if op == '/':
        if rnum == 0:
            raise FormulaError("#DIV/0!")
        return lnum / rnum
    if op == '^':
        try:
            result = lnum ** rnum
        except (OverflowError, ValueError, ZeroDivisionError):
            raise FormulaError("#NUM!")
        if isinstance(result, complex):
            raise FormulaError("#NUM!")
        return result
    raise FormulaError("#VALUE!", f"Unknown operator: {op}")


# ── reference parsing ──────────────────────────────────────────────────────
_A1_RE = re.compile(r"^\$?([A-Za-z]+)\$?(\d+)$")
_COL_RE = re.compile(r"^\$?([A-Za-z]+)$")
_ROW_RE = re.compile(r"^\$?(\d+)$")


def _col_to_num(col: str) -> int:
    n = 0
    for ch in col.upper():
        n = n * 26 + (ord(ch) - ord('A') + 1)
    return n - 1


def _num_to_col(n: int) -> str:
    n += 1
    s = ""
    while n > 0:
        n -= 1
        s = chr(ord('A') + n % 26) + s
        n //= 26
    return s


def _coords_to_a1(row: int, col: int) -> str:
    return f"{_num_to_col(col)}{row + 1}"


def _a1_to_coords(a1: str) -> tuple[int, int]:
    m = _A1_RE.match(a1.strip())
    if not m:
        raise FormulaError("#REF!", f"Invalid reference: {a1}")
    col = _col_to_num(m.group(1))
    row = int(m.group(2)) - 1
    if row < 0 or col < 0:
        raise FormulaError("#REF!", f"Invalid reference: {a1}")
    return row, col


# ── FormulaContext ─────────────────────────────────────────────────────────
class FormulaContext:
    """Evaluation context: workbook, current sheet/cell, circular detection."""
    def __init__(self, workbook: 'Workbook', sheet_name: str,
                 current_cell: tuple[int, int],
                 evaluating: Optional[set[str]] = None,
                 engine: Optional['FormulaEngine'] = None):
        self.workbook = workbook
        self.sheet_name = sheet_name
        self.current_cell = current_cell
        self.evaluating: set[str] = evaluating if evaluating is not None else set()
        self.engine = engine

    def _engine(self) -> 'FormulaEngine':
        return self.engine if self.engine is not None else self.workbook.engine

    # named-range aware cell access
    def get_cell(self, ref: str) -> Any:
        return self._engine().resolve_cell(ref, self)

    def get_range(self, ref: str) -> list[list[Any]]:
        return self._engine().resolve_range(ref, self)

    # backwards-compatible helpers
    def _parse_ref(self, ref: str) -> tuple[str, str]:
        if '!' in ref:
            sheet_part, cell_part = ref.split('!', 1)
            return sheet_part.strip("'"), cell_part
        return self.sheet_name, ref

    def _a1_to_coords(self, a1: str) -> tuple[int, int]:
        return _a1_to_coords(a1)

    @staticmethod
    def _to_number_static(value: Any) -> float:
        return _to_number_lenient(value)

    @staticmethod
    def _to_logical(value: Any) -> bool:
        return _to_logical(value)


# ── function registry ──────────────────────────────────────────────────────
class FunctionHandler:
    def __init__(self, handler: Callable, min_args: int = 0, max_args: int = -1,
                 variadic: bool = False, categories: Optional[list[str]] = None):
        self.handler = handler
        self.min_args = min_args
        self.max_args = max_args if max_args > 0 else float('inf')
        self.variadic = variadic
        self.categories = categories or []

    def validate_args(self, args: list[Any]) -> None:
        if len(args) < self.min_args:
            raise FormulaError("#VALUE!", f"Too few arguments (need {self.min_args}, got {len(args)})")
        if len(args) > self.max_args and not self.variadic:
            raise FormulaError("#VALUE!", f"Too many arguments (max {self.max_args}, got {len(args)})")


class FormulaRegistry:
    FUNCTIONS: dict[str, FunctionHandler] = {}

    @classmethod
    def register(cls, name: str, min_args: int = 0, max_args: int = -1,
                 variadic: bool = False, categories: Optional[list[str]] = None):
        def decorator(func):
            cls.FUNCTIONS[name.upper()] = FunctionHandler(func, min_args, max_args, variadic, categories)
            return func
        return decorator


def _reg(name, **kw):
    return FormulaRegistry.register(name, **kw)


# ======================= MATH =======================
@_reg("SUM", min_args=1, variadic=True, categories=["Math"])
def func_sum(*args, context=None) -> float:
    total = 0.0
    for arg in args:
        if isinstance(arg, FormulaError):
            raise arg
        total += sum(_numeric_values(arg))
    return total


@_reg("AVERAGE", min_args=0, variadic=True, categories=["Statistical"])
def func_average(*args, context=None) -> float:
    nums: list[float] = []
    for arg in args:
        nums.extend(_numeric_values(arg))
    if not nums:
        raise FormulaError("#DIV/0!")
    return sum(nums) / len(nums)


@_reg("COUNT", min_args=1, variadic=True, categories=["Statistical"])
def func_count(*args, context=None) -> int:
    count = 0
    for arg in args:
        for v in _flatten(arg):
            if isinstance(v, bool):
                continue
            if isinstance(v, (int, float)) and not (isinstance(v, float) and math.isnan(v)):
                count += 1
            elif isinstance(v, str) and _NUMERIC_RE.match(v.strip()):
                count += 1
    return count


@_reg("COUNTA", min_args=1, variadic=True, categories=["Statistical"])
def func_counta(*args, context=None) -> int:
    count = 0
    for arg in args:
        for v in _flatten(arg):
            if v is None or v == "" or isinstance(v, FormulaError):
                continue
            count += 1
    return count


@_reg("COUNTIF", min_args=2, max_args=2, categories=["Statistical"])
def func_countif(range_val, criteria, context=None) -> int:
    return sum(1 for v in _flatten(range_val) if _match_criteria(v, criteria))


@_reg("SUMIF", min_args=2, max_args=3, categories=["Math"])
def func_sumif(range_val, criteria, sum_range=None, context=None) -> float:
    values = _flatten(range_val)
    if sum_range is not None:
        sums = _flatten(sum_range)
    else:
        sums = values
    total = 0.0
    for i, val in enumerate(values):
        if _match_criteria(val, criteria):
            candidate = sums[i] if i < len(sums) else 0
            if isinstance(candidate, FormulaError):
                raise candidate
            total += _to_number_lenient(candidate)
    return total


@_reg("AVERAGEIF", min_args=2, max_args=3, categories=["Statistical"])
def func_averageif(range_val, criteria, avg_range=None, context=None) -> float:
    values = _flatten(range_val)
    picks = _flatten(avg_range) if avg_range is not None else values
    matched: list[float] = []
    for i, val in enumerate(values):
        if _match_criteria(val, criteria):
            candidate = picks[i] if i < len(picks) else 0
            if isinstance(candidate, FormulaError):
                raise candidate
            n = _numeric_values(candidate)
            if n:
                matched.append(n[0])
    if not matched:
        raise FormulaError("#DIV/0!")
    return sum(matched) / len(matched)


@_reg("MAX", min_args=1, variadic=True, categories=["Statistical"])
def func_max(*args, context=None) -> float:
    nums: list[float] = []
    for arg in args:
        nums.extend(_numeric_values(arg))
    return max(nums) if nums else 0.0


@_reg("MIN", min_args=1, variadic=True, categories=["Statistical"])
def func_min(*args, context=None) -> float:
    nums: list[float] = []
    for arg in args:
        nums.extend(_numeric_values(arg))
    return min(nums) if nums else 0.0


@_reg("ROUND", min_args=2, max_args=2, categories=["Math"])
def func_round(number, digits, context=None) -> float:
    num = _to_number(number)
    dig = int(_to_number(digits))
    mult = 10.0 ** dig
    # Excel rounds half away from zero
    if num >= 0:
        return math.floor(num * mult + 0.5) / mult
    return math.ceil(num * mult - 0.5) / mult


@_reg("ROUNDUP", min_args=2, max_args=2, categories=["Math"])
def func_roundup(number, digits, context=None) -> float:
    num = _to_number(number)
    dig = int(_to_number(digits))
    mult = 10.0 ** dig
    return (math.ceil(num * mult) if num >= 0 else math.floor(num * mult)) / mult


@_reg("ROUNDDOWN", min_args=2, max_args=2, categories=["Math"])
def func_rounddown(number, digits, context=None) -> float:
    num = _to_number(number)
    dig = int(_to_number(digits))
    mult = 10.0 ** dig
    return (math.floor(num * mult) if num >= 0 else math.ceil(num * mult)) / mult


@_reg("ABS", min_args=1, max_args=1, categories=["Math"])
def func_abs(number, context=None) -> float:
    return abs(_to_number(number))


@_reg("SQRT", min_args=1, max_args=1, categories=["Math"])
def func_sqrt(number, context=None) -> float:
    num = _to_number(number)
    if num < 0:
        raise FormulaError("#NUM!")
    return math.sqrt(num)


@_reg("POWER", min_args=2, max_args=2, categories=["Math"])
def func_power(number, power, context=None) -> float:
    try:
        result = _to_number(number) ** _to_number(power)
    except (OverflowError, ValueError, ZeroDivisionError):
        raise FormulaError("#NUM!")
    if isinstance(result, complex):
        raise FormulaError("#NUM!")
    return result


@_reg("LOG", min_args=1, max_args=2, categories=["Math"])
def func_log(number, base=None, context=None) -> float:
    num = _to_number(number)
    if num <= 0:
        raise FormulaError("#NUM!")
    if base is not None:
        b = _to_number(base)
        if b <= 0 or b == 1:
            raise FormulaError("#NUM!")
        return math.log(num, b)
    return math.log(num)


@_reg("LN", min_args=1, max_args=1, categories=["Math"])
def func_ln(number, context=None) -> float:
    num = _to_number(number)
    if num <= 0:
        raise FormulaError("#NUM!")
    return math.log(num)


@_reg("LOG10", min_args=1, max_args=1, categories=["Math"])
def func_log10(number, context=None) -> float:
    num = _to_number(number)
    if num <= 0:
        raise FormulaError("#NUM!")
    return math.log10(num)


@_reg("EXP", min_args=1, max_args=1, categories=["Math"])
def func_exp(number, context=None) -> float:
    try:
        return math.exp(_to_number(number))
    except OverflowError:
        raise FormulaError("#NUM!")


@_reg("PI", min_args=0, max_args=0, categories=["Math"])
def func_pi(context=None) -> float:
    return math.pi


# ======================= STATISTICAL =======================
def _sample_stdev(nums: list[float]) -> float:
    if len(nums) < 2:
        raise FormulaError("#DIV/0!")
    m = sum(nums) / len(nums)
    return math.sqrt(sum((x - m) ** 2 for x in nums) / (len(nums) - 1))


def _pop_stdev(nums: list[float]) -> float:
    if not nums:
        raise FormulaError("#DIV/0!")
    m = sum(nums) / len(nums)
    return math.sqrt(sum((x - m) ** 2 for x in nums) / len(nums))


def _percentile(nums: list[float], k: float) -> float:
    if not nums:
        raise FormulaError("#NUM!")
    s = sorted(nums)
    if len(s) == 1:
        return s[0]
    idx = k * (len(s) - 1)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (idx - lo)


@_reg("STDEV", min_args=1, variadic=True, categories=["Statistical"])
def func_stdev(*args, context=None) -> float:
    nums: list[float] = []
    for arg in args:
        nums.extend(_numeric_values(arg))
    return _sample_stdev(nums)


@_reg("STDEV.P", min_args=1, variadic=True, categories=["Statistical"])
def func_stdev_p(*args, context=None) -> float:
    nums: list[float] = []
    for arg in args:
        nums.extend(_numeric_values(arg))
    return _pop_stdev(nums)


@_reg("STDEV.S", min_args=1, variadic=True, categories=["Statistical"])
def func_stdev_s(*args, context=None) -> float:
    nums: list[float] = []
    for arg in args:
        nums.extend(_numeric_values(arg))
    return _sample_stdev(nums)


@_reg("VAR", min_args=1, variadic=True, categories=["Statistical"])
def func_var(*args, context=None) -> float:
    nums: list[float] = []
    for arg in args:
        nums.extend(_numeric_values(arg))
    if len(nums) < 2:
        raise FormulaError("#DIV/0!")
    m = sum(nums) / len(nums)
    return sum((x - m) ** 2 for x in nums) / (len(nums) - 1)


@_reg("VAR.P", min_args=1, variadic=True, categories=["Statistical"])
def func_var_p(*args, context=None) -> float:
    nums: list[float] = []
    for arg in args:
        nums.extend(_numeric_values(arg))
    if not nums:
        raise FormulaError("#DIV/0!")
    m = sum(nums) / len(nums)
    return sum((x - m) ** 2 for x in nums) / len(nums)


@_reg("PERCENTILE", min_args=2, max_args=2, categories=["Statistical"])
def func_percentile(range_val, k, context=None) -> float:
    nums = _numeric_values(range_val)
    k_val = _to_number(k)
    if k_val < 0 or k_val > 1:
        raise FormulaError("#NUM!")
    return _percentile(nums, k_val)


@_reg("QUARTILE", min_args=2, max_args=2, categories=["Statistical"])
def func_quartile(range_val, quart, context=None) -> float:
    nums = _numeric_values(range_val)
    q = int(_to_number(quart))
    if q < 0 or q > 4:
        raise FormulaError("#NUM!")
    return _percentile(nums, q / 4.0)


@_reg("CORREL", min_args=2, max_args=2, categories=["Statistical"])
def func_correl(range1, range2, context=None) -> float:
    a = _numeric_values(range1)
    b = _numeric_values(range2)
    pairs = [(x, y) for x, y in zip(a, b)]
    if len(pairs) < 2:
        raise FormulaError("#NUM!")
    n = len(pairs)
    ma = sum(p[0] for p in pairs) / n
    mb = sum(p[1] for p in pairs) / n
    cov = sum((p[0] - ma) * (p[1] - mb) for p in pairs)
    va = sum((p[0] - ma) ** 2 for p in pairs)
    vb = sum((p[1] - mb) ** 2 for p in pairs)
    if va == 0 or vb == 0:
        raise FormulaError("#DIV/0!")
    return cov / math.sqrt(va * vb)


@_reg("SLOPE", min_args=2, max_args=2, categories=["Statistical"])
def func_slope(known_ys, known_xs, context=None) -> float:
    ys = _numeric_values(known_ys)
    xs = _numeric_values(known_xs)
    pairs = list(zip(xs, ys))
    if len(pairs) < 2:
        raise FormulaError("#NUM!")
    return _linreg(pairs)[0]


@_reg("INTERCEPT", min_args=2, max_args=2, categories=["Statistical"])
def func_intercept(known_ys, known_xs, context=None) -> float:
    ys = _numeric_values(known_ys)
    xs = _numeric_values(known_xs)
    pairs = list(zip(xs, ys))
    if len(pairs) < 2:
        raise FormulaError("#NUM!")
    return _linreg(pairs)[1]


def _linreg(pairs: list[tuple[float, float]]) -> tuple[float, float]:
    n = len(pairs)
    mx = sum(p[0] for p in pairs) / n
    my = sum(p[1] for p in pairs) / n
    denom = sum((p[0] - mx) ** 2 for p in pairs)
    if denom == 0:
        raise FormulaError("#DIV/0!")
    slope = sum((p[0] - mx) * (p[1] - my) for p in pairs) / denom
    return slope, my - slope * mx


# ======================= LOGICAL =======================
@_reg("IF", min_args=3, max_args=3, categories=["Logical"])
def func_if(logical_test, value_if_true, value_if_false, context=None):
    return value_if_true if _to_logical(logical_test) else value_if_false


@_reg("IFERROR", min_args=2, max_args=2, categories=["Logical"])
def func_iferror(value, value_if_error, context=None):
    if isinstance(value, FormulaError):
        return value_if_error
    if isinstance(value, list):
        # propagate nested errors inside arrays
        flat = _flatten(value)
        if any(isinstance(v, FormulaError) for v in flat):
            return value_if_error
    return value


@_reg("IFNA", min_args=2, max_args=2, categories=["Logical"])
def func_ifna(value, value_if_na, context=None):
    if isinstance(value, FormulaError) and value.error_type == "#N/A":
        return value_if_na
    return value


@_reg("AND", min_args=1, variadic=True, categories=["Logical"])
def func_and(*args, context=None) -> bool:
    for arg in args:
        for v in _flatten(arg):
            if isinstance(v, FormulaError):
                raise v
            if v is None or v == "":
                continue
            if not _to_logical(v):
                return False
    return True


@_reg("OR", min_args=1, variadic=True, categories=["Logical"])
def func_or(*args, context=None) -> bool:
    for arg in args:
        for v in _flatten(arg):
            if isinstance(v, FormulaError):
                raise v
            if v is None or v == "":
                continue
            if _to_logical(v):
                return True
    return False


@_reg("NOT", min_args=1, max_args=1, categories=["Logical"])
def func_not(logical, context=None) -> bool:
    return not _to_logical(logical)


@_reg("TRUE", min_args=0, max_args=0, categories=["Logical"])
def func_true(context=None) -> bool:
    return True


@_reg("FALSE", min_args=0, max_args=0, categories=["Logical"])
def func_false(context=None) -> bool:
    return False


# ======================= LOOKUP =======================
@_reg("VLOOKUP", min_args=3, max_args=4, categories=["Lookup"])
def func_vlookup(lookup_value, table_array, col_index_num, range_lookup=True, context=None):
    table = table_array if isinstance(table_array, list) else [[table_array]]
    # normalize to 2-D
    rows: list[list[Any]] = []
    for r in table:
        rows.append(r if isinstance(r, list) else [r])
    if not rows:
        raise FormulaError("#N/A")
    col_idx = int(_to_number(col_index_num)) - 1
    ncols = max(len(r) for r in rows)
    if col_idx < 0 or col_idx >= ncols:
        raise FormulaError("#REF!", "col_index_num out of range")
    exact = not _to_logical(range_lookup)
    key = lookup_value
    if exact:
        for row in rows:
            first = row[0] if row else None
            if _values_equal(first, key):
                return row[col_idx] if col_idx < len(row) else None
        raise FormulaError("#N/A")
    # approximate match: assume sorted ascending first column; find largest <= key
    best = None
    for row in rows:
        first = row[0] if row else None
        if isinstance(first, (int, float)) and not isinstance(first, bool):
            try:
                if float(first) <= _to_number(key):
                    best = row
                else:
                    break
            except FormulaError:
                continue
        elif _values_equal(first, key):
            return row[col_idx] if col_idx < len(row) else None
    if best is not None:
        return best[col_idx] if col_idx < len(best) else None
    raise FormulaError("#N/A")


@_reg("HLOOKUP", min_args=3, max_args=4, categories=["Lookup"])
def func_hlookup(lookup_value, table_array, row_index_num, range_lookup=True, context=None):
    table = table_array if isinstance(table_array, list) else [[table_array]]
    rows: list[list[Any]] = [r if isinstance(r, list) else [r] for r in table]
    if not rows:
        raise FormulaError("#N/A")
    first_row = rows[0]
    row_idx = int(_to_number(row_index_num)) - 1
    if row_idx < 0 or row_idx >= len(rows):
        raise FormulaError("#REF!", "row_index_num out of range")
    exact = not _to_logical(range_lookup)
    ncols = max(len(r) for r in rows)
    if exact:
        for c in range(len(first_row)):
            if _values_equal(first_row[c], lookup_value):
                target = rows[row_idx]
                return target[c] if c < len(target) else None
        raise FormulaError("#N/A")
    best_c = None
    for c in range(len(first_row)):
        v = first_row[c]
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            try:
                if float(v) <= _to_number(lookup_value):
                    best_c = c
                else:
                    break
            except FormulaError:
                continue
    if best_c is not None:
        target = rows[row_idx]
        return target[best_c] if best_c < len(target) else None
    raise FormulaError("#N/A")


@_reg("INDEX", min_args=2, max_args=3, categories=["Lookup"])
def func_index(array, row_num, col_num=None, context=None):
    arr = array if isinstance(array, list) else [[array]]
    # 1-D arrays
    if arr and not any(isinstance(x, list) for x in arr):
        # treat as single row or column
        if col_num is None:
            r = int(_to_number(row_num)) - 1
            if r < 0 or r >= len(arr):
                raise FormulaError("#REF!")
            return arr[r]
        r = int(_to_number(row_num)) - 1
        c = int(_to_number(col_num)) - 1
        if r == 0 and c < len(arr):
            return arr[c]
        raise FormulaError("#REF!")
    rows = [x if isinstance(x, list) else [x] for x in arr]
    r = int(_to_number(row_num)) - 1
    c = int(_to_number(col_num)) - 1 if col_num is not None else 0
    if r < 0 or r >= len(rows):
        raise FormulaError("#REF!")
    row = rows[r]
    if c < 0 or c >= len(row):
        raise FormulaError("#REF!")
    return row[c]


@_reg("MATCH", min_args=2, max_args=3, categories=["Lookup"])
def func_match(lookup_value, lookup_array, match_type=1, context=None) -> int:
    arr = _flatten(lookup_array)
    mt = int(_to_number(match_type))
    if mt == 0:
        for i, v in enumerate(arr):
            if _values_equal(v, lookup_value):
                return i + 1
        raise FormulaError("#N/A")
    if mt == 1:
        # ascending order: largest value <= lookup
        best = None
        for i, v in enumerate(arr):
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                if float(v) <= _to_number(lookup_value):
                    best = i
                else:
                    break
            elif _values_equal(v, lookup_value):
                return i + 1
        if best is not None:
            return best + 1
        raise FormulaError("#N/A")
    if mt == -1:
        best = None
        for i, v in enumerate(arr):
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                if float(v) >= _to_number(lookup_value):
                    best = i
                else:
                    break
            elif _values_equal(v, lookup_value):
                return i + 1
        if best is not None:
            return best + 1
        raise FormulaError("#N/A")
    raise FormulaError("#N/A")


@_reg("INDIRECT", min_args=1, max_args=2, categories=["Lookup"])
def func_indirect(ref_text, a1_style=True, context=None):
    if context is None:
        raise FormulaError("#REF!")
    ref = _to_text(ref_text).strip()
    if not ref:
        raise FormulaError("#REF!")
    try:
        # range?
        if ':' in ref.split('!')[-1]:
            return context.get_range(ref)
        return context.get_cell(ref)
    except FormulaError:
        raise
    except Exception:
        raise FormulaError("#REF!", f"Invalid reference: {ref}")


# ======================= TEXT =======================
@_reg("TEXT", min_args=2, max_args=2, categories=["Text"])
def func_text(value, format_text, context=None) -> str:
    num = _to_number(value)
    fmt = _to_text(format_text)
    # Minimal Excel-style format support
    if "0.00" in fmt:
        return f"{num:.2f}"
    if "0.0" in fmt:
        return f"{num:.1f}"
    if fmt in ("0", "#,##0"):
        return f"{round(num):,.0f}".replace(",", "") if fmt == "0" else f"{num:,.0f}"
    if "%" in fmt:
        return f"{num * 100:.0f}%"
    return _to_text(num)


@_reg("CONCAT", min_args=1, variadic=True, categories=["Text"])
def func_concat(*args, context=None) -> str:
    parts = []
    for arg in args:
        for v in _flatten(arg):
            if isinstance(v, FormulaError):
                raise v
            if v is None:
                continue
            parts.append(_to_text(v))
    return "".join(parts)


@_reg("CONCATENATE", min_args=1, variadic=True, categories=["Text"])
def func_concatenate(*args, context=None) -> str:
    return func_concat(*args, context=context)


@_reg("LEFT", min_args=1, max_args=2, categories=["Text"])
def func_left(text, num_chars=None, context=None) -> str:
    t = _to_text(text)
    n = int(_to_number(num_chars)) if num_chars is not None else 1
    if n < 0:
        raise FormulaError("#VALUE!")
    return t[:n]


@_reg("RIGHT", min_args=1, max_args=2, categories=["Text"])
def func_right(text, num_chars=None, context=None) -> str:
    t = _to_text(text)
    n = int(_to_number(num_chars)) if num_chars is not None else 1
    if n < 0:
        raise FormulaError("#VALUE!")
    return t[len(t) - n:] if n else ""


@_reg("MID", min_args=3, max_args=3, categories=["Text"])
def func_mid(text, start_num, num_chars, context=None) -> str:
    t = _to_text(text)
    start = int(_to_number(start_num)) - 1
    n = int(_to_number(num_chars))
    if start < 0 or n < 0:
        raise FormulaError("#VALUE!")
    if start >= len(t):
        return ""
    return t[start:start + n]


@_reg("LEN", min_args=1, max_args=1, categories=["Text"])
def func_len(text, context=None) -> int:
    return len(_to_text(text))


@_reg("TRIM", min_args=1, max_args=1, categories=["Text"])
def func_trim(text, context=None) -> str:
    return " ".join(_to_text(text).split())


@_reg("UPPER", min_args=1, max_args=1, categories=["Text"])
def func_upper(text, context=None) -> str:
    return _to_text(text).upper()


@_reg("LOWER", min_args=1, max_args=1, categories=["Text"])
def func_lower(text, context=None) -> str:
    return _to_text(text).lower()


@_reg("PROPER", min_args=1, max_args=1, categories=["Text"])
def func_proper(text, context=None) -> str:
    return _to_text(text).title()


# ======================= DATE =======================
@_reg("TODAY", min_args=0, max_args=0, categories=["Date"])
def func_today(context=None) -> date:
    return datetime.now().date()


@_reg("NOW", min_args=0, max_args=0, categories=["Date"])
def func_now(context=None) -> datetime:
    return datetime.now()


@_reg("DATE", min_args=3, max_args=3, categories=["Date"])
def func_date(year, month, day, context=None) -> date:
    y = int(_to_number(year))
    m = int(_to_number(month))
    d = int(_to_number(day))
    # Excel normalizes out-of-range months/days
    base = date(y, 1, 1)
    # month shift
    total_months = (y * 12 + (m - 1))
    ny = total_months // 12
    nm = total_months % 12 + 1
    try:
        first = date(ny, nm, 1)
    except ValueError:
        raise FormulaError("#NUM!")
    result = first + timedelta(days=d - 1)
    return result


@_reg("YEAR", min_args=1, max_args=1, categories=["Date"])
def func_year(serial_number, context=None) -> int:
    return _to_datetime(serial_number).year


@_reg("MONTH", min_args=1, max_args=1, categories=["Date"])
def func_month(serial_number, context=None) -> int:
    return _to_datetime(serial_number).month


@_reg("DAY", min_args=1, max_args=1, categories=["Date"])
def func_day(serial_number, context=None) -> int:
    return _to_datetime(serial_number).day


@_reg("EOMONTH", min_args=2, max_args=2, categories=["Date"])
def func_eomonth(start_date, months, context=None) -> date:
    dt = _to_datetime(start_date)
    months_int = int(_to_number(months))
    total = dt.year * 12 + (dt.month - 1) + months_int
    ny = total // 12
    nm = total % 12 + 1
    if nm == 12:
        nxt = date(ny + 1, 1, 1)
    else:
        nxt = date(ny, nm + 1, 1)
    return nxt - timedelta(days=1)


@_reg("WEEKDAY", min_args=1, max_args=2, categories=["Date"])
def func_weekday(serial_number, return_type=1, context=None) -> int:
    dt = _to_datetime(serial_number)
    rt = int(_to_number(return_type))
    py = dt.weekday()  # Mon=0..Sun=6
    if rt == 1:
        return (py + 1) % 7 + 1   # 1=Sun..7=Sat
    if rt == 2:
        return py + 1             # 1=Mon..7=Sun
    if rt == 3:
        return py                 # 0=Mon..6=Sun
    # 11-17 variants
    if 11 <= rt <= 17:
        start = rt - 11  # Mon=0..Sun=6 start
        return (py - start) % 7 + 1
    return (py + 1) % 7 + 1


# ── FormulaParser ──────────────────────────────────────────────────────────
class FormulaParser:
    """Recursive-descent parser producing an AST. No eval()."""
    OPERATORS = {
        '^': (5, 'right'),
        '*': (4, 'left'), '/': (4, 'left'),
        '+': (3, 'left'), '-': (3, 'left'),
        '&': (2, 'left'),
        '=': (1, 'left'), '<>': (1, 'left'),
        '<': (1, 'left'), '>': (1, 'left'),
        '<=': (1, 'left'), '>=': (1, 'left'),
    }

    def __init__(self):
        self.tokens: list[dict[str, Any]] = []
        self.pos = 0
        self.formula = ""

    def parse(self, formula: str) -> ASTNode:
        self.formula = formula.strip()
        if self.formula.startswith('='):
            self.formula = self.formula[1:]
        self.tokens = self._tokenize(self.formula)
        self.pos = 0
        if not self.tokens or self.tokens[0]['type'] == 'EOF':
            raise FormulaError("#VALUE!", "Empty formula")
        node = self._parse_expression(0)
        while self.pos < len(self.tokens) and self.tokens[self.pos]['type'] == 'EOF':
            self._advance()
        if self.pos < len(self.tokens):
            raise FormulaError("#VALUE!", "Unexpected tokens after expression")
        return node

    # ---- tokenizer ----
    def _tokenize(self, formula: str) -> list[dict[str, Any]]:
        tokens: list[dict[str, Any]] = []
        i = 0
        n = len(formula)
        while i < n:
            ch = formula[i]
            if ch.isspace():
                i += 1
                continue
            # numbers (incl. scientific)
            if ch.isdigit() or (ch == '.' and i + 1 < n and formula[i + 1].isdigit()):
                start = i
                has_dot = False
                has_exp = False
                while i < n:
                    c = formula[i]
                    if c.isdigit():
                        i += 1
                    elif c == '.' and not has_dot and not has_exp:
                        has_dot = True
                        i += 1
                    elif c in ('e', 'E') and not has_exp and i + 1 < n and (formula[i + 1].isdigit() or formula[i + 1] in ('+', '-')):
                        has_exp = True
                        i += 1
                        if i < n and formula[i] in ('+', '-'):
                            i += 1
                    else:
                        break
                num_str = formula[start:i]
                # full-row range like 1:1 or 1:2 (row references)
                if not has_dot and not has_exp and i < n and formula[i] == ':' and i + 1 < n and formula[i + 1].isdigit():
                    j = i + 1
                    while j < n and formula[j].isdigit():
                        j += 1
                    tokens.append({'type': 'range', 'value': formula[start:j], 'start': start, 'end': j})
                    i = j
                    continue
                try:
                    value: Any = float(num_str) if (has_dot or has_exp) else int(num_str)
                except ValueError:
                    value = num_str
                tokens.append({'type': 'number', 'value': value, 'start': start, 'end': i})
                continue
            # strings
            if ch == '"':
                start = i
                i += 1
                buf = []
                while i < n:
                    if formula[i] == '"':
                        if i + 1 < n and formula[i + 1] == '"':
                            buf.append('"')
                            i += 2
                            continue
                        break
                    buf.append(formula[i])
                    i += 1
                if i >= n:
                    raise FormulaError("#VALUE!", "Unterminated string")
                tokens.append({'type': 'string', 'value': "".join(buf), 'start': start, 'end': i + 1})
                i += 1
                continue
            # quoted sheet name: 'Sheet Name'!A1[:B2]
            if ch == "'":
                start = i
                i += 1
                sbuf = []
                while i < n:
                    if formula[i] == "'":
                        if i + 1 < n and formula[i + 1] == "'":
                            sbuf.append("'")
                            i += 2
                            continue
                        break
                    sbuf.append(formula[i])
                    i += 1
                if i >= n:
                    raise FormulaError("#VALUE!", "Unterminated quoted sheet name")
                sheet = "".join(sbuf)
                i += 1  # closing quote
                if i < n and formula[i] == '!':
                    i += 1
                    ref_start = i
                    while i < n and (formula[i].isalnum() or formula[i] in ':$'):
                        i += 1
                    ref = formula[ref_start:i]
                    if not ref:
                        raise FormulaError("#VALUE!", "Missing cell reference after sheet name")
                    tokens.append({'type': self._ref_type(ref), 'value': f"{sheet}!{ref}", 'start': start, 'end': i})
                    continue
                raise FormulaError("#VALUE!", "Expected '!' after quoted sheet name")
            # array literal {1,2;3,4}
            if ch == '{':
                tokens.append({'type': 'array_open', 'value': ch, 'start': i, 'end': i + 1})
                i += 1
                continue
            if ch == '}':
                tokens.append({'type': 'array_close', 'value': ch, 'start': i, 'end': i + 1})
                i += 1
                continue
            if ch == ';':
                tokens.append({'type': 'array_row', 'value': ch, 'start': i, 'end': i + 1})
                i += 1
                continue
            # $ absolute marker
            if ch == '$':
                # part of reference; parse the reference including $
                m = re.match(r"\$?[A-Za-z]+\$?\d+|\$?[A-Za-z]+(?![A-Za-z0-9])|\$?\d+", formula[i:])
                # letter handling below; just emit nothing here and let the alpha branch catch.
                # We need to include '$' in reference parsing; re-handle:
                start = i
                j = i
                # try match full reference at position i
                ref_match = re.match(r"\$?([A-Za-z]+\$?\d+|[A-Za-z]+(?=$|[^A-Za-z0-9$])|[A-Za-z]+:\$?[A-Za-z]+|\d+:\d+|[A-Za-z]+:\d+|\d+:\$?[A-Za-z]+\$?\d+|\$?[A-Za-z]+\$?\d+:\$?[A-Za-z]+\$?\d+|\$?[A-Za-z]+\$?\d+:\$?[A-Za-z]+|\$?[A-Za-z]+:\$?[A-Za-z]+\$?\d+)", formula[i:])
                # simpler: greedy consume [$A-Za-z0-9:] then classify
                k = i
                while k < n and (formula[k].isalnum() or formula[k] in '$:'):
                    k += 1
                ref = formula[i:k]
                if not ref:
                    raise FormulaError("#VALUE!", "Unexpected '$'")
                tokens.append({'type': self._ref_type(ref), 'value': ref, 'start': start, 'end': k})
                i = k
                continue
            # words: function name, boolean, reference, range
            if ch.isalpha() or ch in ('_', '\\'):
                start = i
                # consume word chars + sheet-qualified pieces + range + $
                while i < n and (formula[i].isalnum() or formula[i] in ('_', '$', ':', '.', "'")):
                    # stop at '!' handling separately
                    if formula[i] == "'":
                        break
                    i += 1
                word = formula[start:i]
                # sheet!ref
                if i < n and formula[i] == '!':
                    i += 1
                    ref_start = i
                    while i < n and (formula[i].isalnum() or formula[i] in '$:'):
                        i += 1
                    ref = formula[ref_start:i]
                    sheet = word.strip("'")
                    full = f"{sheet}!{ref}"
                    tokens.append({'type': self._ref_type(ref), 'value': full, 'start': start, 'end': i})
                    continue
                # range A1:B2 (no sheet)
                if ':' in word:
                    tokens.append({'type': self._ref_type(word), 'value': word, 'start': start, 'end': i})
                    continue
                # function name?
                if i < n and formula[i] == '(':
                    # don't consume '('; keyword check first
                    upper = word.upper()
                    if upper in ('TRUE', 'FALSE') and word == upper:
                        # TRUE( / FALSE( -> treat as function actually
                        tokens.append({'type': 'function', 'value': word, 'start': start, 'end': i})
                    else:
                        tokens.append({'type': 'function', 'value': word, 'start': start, 'end': i})
                    continue
                upper = word.upper()
                if upper == 'TRUE' and ':' not in word and '!' not in word:
                    tokens.append({'type': 'boolean', 'value': True, 'start': start, 'end': i})
                    continue
                if upper == 'FALSE' and ':' not in word and '!' not in word:
                    tokens.append({'type': 'boolean', 'value': False, 'start': start, 'end': i})
                    continue
                tokens.append({'type': self._ref_type(word), 'value': word, 'start': start, 'end': i})
                continue
            # operators
            matched = False
            for op_len in (2, 1):
                if i + op_len <= n and formula[i:i + op_len] in self.OPERATORS:
                    tokens.append({'type': 'operator', 'value': formula[i:i + op_len], 'start': i, 'end': i + op_len})
                    i += op_len
                    matched = True
                    break
            if matched:
                continue
            if ch == '(':
                tokens.append({'type': 'lparen', 'value': ch, 'start': i, 'end': i + 1})
                i += 1
                continue
            if ch == ')':
                tokens.append({'type': 'rparen', 'value': ch, 'start': i, 'end': i + 1})
                i += 1
                continue
            if ch == ',':
                tokens.append({'type': 'comma', 'value': ch, 'start': i, 'end': i + 1})
                i += 1
                continue
            if ch == '%':
                tokens.append({'type': 'percent', 'value': ch, 'start': i, 'end': i + 1})
                i += 1
                continue
            raise FormulaError("#VALUE!", f"Unexpected character: {ch}")
        tokens.append({'type': 'EOF', 'value': None, 'start': n, 'end': n})
        return tokens

    @staticmethod
    def _ref_type(ref: str) -> str:
        core = ref.split('!')[-1]
        if ':' in core:
            return 'range'
        return 'reference'

    def _current(self) -> dict[str, Any]:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else {'type': 'EOF'}

    def _advance(self) -> dict[str, Any]:
        tok = self._current()
        self.pos += 1
        return tok

    def _parse_expression(self, min_precedence: int = 0) -> ASTNode:
        left = self._parse_primary()
        # postfix percent
        while self._current()['type'] == 'percent':
            self._advance()
            left = ASTNode(NodeType.OPERATOR, value='%', children=[left])
        while True:
            tok = self._current()
            if tok['type'] != 'operator':
                break
            op = tok['value']
            precedence, associativity = self.OPERATORS[op]
            if precedence < min_precedence:
                break
            self._advance()
            next_min = precedence + 1 if associativity == 'left' else precedence
            right = self._parse_expression(next_min)
            # percent on right
            while self._current()['type'] == 'percent':
                self._advance()
                right = ASTNode(NodeType.OPERATOR, value='%', children=[right])
            left = ASTNode(NodeType.OPERATOR, value=op, children=[left, right],
                           token_start=tok['start'], token_end=tok['end'])
        return left

    def _parse_primary(self) -> ASTNode:
        tok = self._current()
        t = tok['type']
        if t == 'number':
            self._advance()
            return ASTNode(NodeType.NUMBER, value=tok['value'], token_start=tok['start'], token_end=tok['end'])
        if t == 'string':
            self._advance()
            return ASTNode(NodeType.STRING, value=tok['value'], token_start=tok['start'], token_end=tok['end'])
        if t == 'boolean':
            self._advance()
            return ASTNode(NodeType.BOOLEAN, value=tok['value'], token_start=tok['start'], token_end=tok['end'])
        if t == 'reference':
            self._advance()
            return ASTNode(NodeType.REFERENCE, value=tok['value'], token_start=tok['start'], token_end=tok['end'])
        if t == 'range':
            self._advance()
            return ASTNode(NodeType.RANGE, value=tok['value'], token_start=tok['start'], token_end=tok['end'])
        if t == 'function':
            return self._parse_function()
        if t == 'lparen':
            self._advance()
            node = self._parse_expression()
            if self._current()['type'] != 'rparen':
                raise FormulaError("#VALUE!", "Missing closing parenthesis")
            self._advance()
            return node
        if t == 'array_open':
            return self._parse_array()
        if t == 'operator' and tok['value'] in ('+', '-'):
            op = tok['value']
            self._advance()
            operand = self._parse_primary()
            # unary applies to immediate operand; handle percent inside
            return ASTNode(NodeType.OPERATOR, value=op, children=[operand], token_start=tok['start'], token_end=tok['end'])
        raise FormulaError("#VALUE!", f"Unexpected token: {t}")

    def _parse_array(self) -> ASTNode:
        self._advance()  # consume '{'
        rows: list[list[ASTNode]] = [[]]
        if self._current()['type'] == 'array_close':
            self._advance()
            return ASTNode(NodeType.ARRAY, children=[])
        while True:
            rows[-1].append(self._parse_expression(0))
            cur = self._current()['type']
            if cur == 'comma':
                self._advance()
                continue
            if cur == 'array_row':
                self._advance()
                rows.append([])
                continue
            if cur == 'array_close':
                self._advance()
                break
            raise FormulaError("#VALUE!", "Malformed array literal")
        # Build nested ARRAY nodes. Tests expect flat {1,2,3} -> list; we produce
        # a 1-row 2D. SUM flattens. For simplicity return flat list for single row.
        if len(rows) == 1:
            return ASTNode(NodeType.ARRAY, children=rows[0])
        children = [ASTNode(NodeType.ARRAY, children=r) for r in rows]
        return ASTNode(NodeType.ARRAY, children=children)

    def _parse_function(self) -> ASTNode:
        tok = self._advance()  # function name
        func_name = tok['value']
        if func_name.upper() not in FormulaRegistry.FUNCTIONS:
            raise FormulaError("#NAME?", f"Unknown function: {func_name}")
        if self._current()['type'] != 'lparen':
            raise FormulaError("#VALUE!", f"Expected '(' after function name {func_name}")
        self._advance()
        args: list[ASTNode] = []
        if self._current()['type'] != 'rparen':
            while True:
                args.append(self._parse_expression())
                if self._current()['type'] == 'comma':
                    self._advance()
                    continue
                break
        if self._current()['type'] != 'rparen':
            raise FormulaError("#VALUE!", "Missing closing parenthesis for function")
        self._advance()
        return ASTNode(NodeType.FUNCTION, value=func_name, children=args,
                       token_start=tok['start'], token_end=self.tokens[self.pos - 1]['end'])


# ── FormulaEngine ──────────────────────────────────────────────────────────
class FormulaEngine:
    """Evaluate formulas against a Workbook with dependency tracking."""
    def __init__(self, workbook: 'Workbook'):
        self.workbook = workbook
        self.parser = FormulaParser()
        self._cache: dict[str, ASTNode] = {}
        self._dependency_graph: dict[str, set[str]] = defaultdict(set)   # cell -> dependents
        self._reverse_deps: dict[str, set[str]] = defaultdict(set)       # cell -> dependencies
        self._named_ranges: dict[str, str] = {}

    # named ranges
    def create_named_range(self, name: str, sheet_name: str,
                           start_row: int, start_col: int, end_row: int, end_col: int) -> str:
        ref = f"{sheet_name}!{_coords_to_a1(start_row, start_col)}:{_coords_to_a1(end_row, end_col)}"
        self.workbook.named_ranges[name] = ref
        return ref

    def list_named_ranges(self) -> dict[str, str]:
        return dict(self.workbook.named_ranges)

    # evaluation
    def evaluate(self, formula: str, sheet_name: str, row: int, col: int) -> Any:
        """Evaluate ``formula`` at cell (row,col); returns value or FormulaError."""
        cache_key = formula
        if cache_key in self._cache:
            ast = self._cache[cache_key]
        else:
            try:
                ast = self.parser.parse(formula)   # parser errors -> returned FormulaError
            except FormulaError as e:
                return e
            self._cache[cache_key] = ast
        context = FormulaContext(
            workbook=self.workbook,
            sheet_name=sheet_name,
            current_cell=(row, col),
            evaluating=set(),
            engine=self,
        )
        cell_key = f"{sheet_name}!{_coords_to_a1(row, col)}"
        context.evaluating.add(cell_key)
        try:
            result = ast.evaluate(context)
        except FormulaError as e:
            result = e
        except ZeroDivisionError:
            result = FormulaError("#DIV/0!")
        except (ValueError, TypeError) as e:
            result = FormulaError("#VALUE!", str(e))
        except RecursionError:
            result = FormulaError("#CIRC!", "Circular reference or too deeply nested")
        except Exception as e:  # noqa: BLE001
            result = FormulaError("#CALC!", str(e))
        finally:
            context.evaluating.discard(cell_key)
        self._update_dependencies(cell_key, ast)
        return result

    # cell resolution with circular detection
    def resolve_cell(self, ref: str, context: FormulaContext) -> Any:
        name = ref.strip()
        # named range?
        if name.upper() in {k.upper() for k in self.workbook.named_ranges}:
            key = self._named_key(name)
            target = self.workbook.named_ranges[key]
            return self.resolve_range(target, context)
        sheet, cell_ref = self._split_ref(name, context.sheet_name)
        # invalid reference (e.g. #REF!, bad name)
        try:
            row, col = self._ref_to_coords(cell_ref, sheet, context)
        except FormulaError as e:
            return e
        if row < 0 or col < 0:
            return FormulaError("#REF!", f"Invalid reference: {name}")
        cell_key = f"{sheet}!{_coords_to_a1(row, col)}"
        if cell_key in context.evaluating:
            raise FormulaError("#REF!", "Circular reference detected")
        raw = self.workbook.get_cell(sheet, row, col)
        formula = self.workbook.get_formula(sheet, row, col)
        if formula:
            context.evaluating.add(cell_key)
            try:
                inner_ctx = FormulaContext(self.workbook, sheet, (row, col), context.evaluating, engine=self)
                result = self.parser.parse(formula).evaluate(inner_ctx)
            except FormulaError as e:
                result = e
            except ZeroDivisionError:
                result = FormulaError("#DIV/0!")
            except RecursionError:
                result = FormulaError("#CIRC!", "Circular reference")
            except Exception as e:  # noqa: BLE001
                result = FormulaError("#CALC!", str(e))
            finally:
                context.evaluating.discard(cell_key)
            return result
        # plain value; unknown sheet -> None? treat missing sheet as #REF!
        if sheet not in self.workbook.sheets:
            return FormulaError("#REF!", f"Unknown sheet: {sheet}")
        return raw

    def _named_key(self, name: str) -> str:
        for k in self.workbook.named_ranges:
            if k.upper() == name.upper():
                return k
        return name

    def resolve_range(self, ref: str, context: FormulaContext) -> list[list[Any]]:
        name = ref.strip()
        if name.upper() in {k.upper() for k in self.workbook.named_ranges}:
            target = self.workbook.named_ranges[self._named_key(name)]
            return self.resolve_range(target, context)
        sheet, range_ref = self._split_ref(name, context.sheet_name)
        # sheet-level full column/row
        parts = range_ref.split(':')
        if len(parts) == 1:
            # single cell -> 1x1
            try:
                r, c = self._ref_to_coords(parts[0], sheet, context)
            except FormulaError:
                return [[FormulaError("#REF!", f"Invalid reference: {name}")]]
            return [[self._cell_value_at(sheet, r, c, context)]]
        start_ref, end_ref = parts[0], parts[1]
        sheet_start = sheet
        sheet_end = sheet
        if '!' in start_ref:
            sheet_start, start_ref = start_ref.split('!', 1)
        if '!' in end_ref:
            sheet_end, end_ref = end_ref.split('!', 1)
            sheet_end = sheet_end.strip("'")
        sheet = sheet_end or sheet_start
        # full column A:B
        if _COL_RE.match(start_ref.strip().replace('$', '')) and _COL_RE.match(end_ref.strip().replace('$', '')) and not _A1_RE.match(start_ref.strip()) and not _A1_RE.match(end_ref.strip()):
            c1 = _col_to_num(start_ref.strip().replace('$', ''))
            c2 = _col_to_num(end_ref.strip().replace('$', ''))
            return self._range_block(sheet, 0, min(c1, c2), self._max_row(sheet), max(c1, c2), context)
        # full row 1:2
        if _ROW_RE.match(start_ref.strip().replace('$', '')) and _ROW_RE.match(end_ref.strip().replace('$', '')) and not _A1_RE.match(start_ref.strip()) and not _A1_RE.match(end_ref.strip()):
            r1 = int(start_ref.strip().replace('$', '')) - 1
            r2 = int(end_ref.strip().replace('$', '')) - 1
            return self._range_block(sheet, min(r1, r2), 0, max(r1, r2), self._max_col(sheet), context)
        try:
            sr, sc = _a1_to_coords(start_ref.replace('$', ''))
            er, ec = _a1_to_coords(end_ref.replace('$', ''))
        except FormulaError:
            return [[FormulaError("#REF!", f"Invalid range: {name}")]]
        return self._range_block(sheet, min(sr, er), min(sc, ec), max(sr, er), max(sc, ec), context)

    def _range_block(self, sheet, r1, c1, r2, c2, context) -> list[list[Any]]:
        out = []
        for r in range(r1, r2 + 1):
            row = []
            for c in range(c1, c2 + 1):
                row.append(self._cell_value_at(sheet, r, c, context))
            out.append(row)
        return out

    def _cell_value_at(self, sheet, row, col, context) -> Any:
        cell_key = f"{sheet}!{_coords_to_a1(row, col)}"
        formula = self.workbook.get_formula(sheet, row, col)
        if cell_key in context.evaluating and formula:
            return FormulaError("#REF!", "Circular reference detected")
        raw = self.workbook.get_cell(sheet, row, col)
        if formula:
            context.evaluating.add(cell_key)
            try:
                inner = FormulaContext(self.workbook, sheet, (row, col), context.evaluating, engine=self)
                result = self.parser.parse(formula).evaluate(inner)
            except FormulaError as e:
                result = e
            except Exception as e:  # noqa: BLE001
                result = FormulaError("#CALC!", str(e))
            finally:
                context.evaluating.discard(cell_key)
            return result
        return raw

    def _max_row(self, sheet) -> int:
        s = self.workbook.sheets.get(sheet)
        if not s or not s.cells:
            return 0
        return max(r for r, _ in s.cells) + 1

    def _max_col(self, sheet) -> int:
        s = self.workbook.sheets.get(sheet)
        if not s or not s.cells:
            return 0
        return max(c for _, c in s.cells) + 1

    def _ref_to_coords(self, cell_ref: str, sheet: str, context: FormulaContext) -> tuple[int, int]:
        cell_ref = cell_ref.strip()
        # #REF! sentinel
        if cell_ref.upper() in ("#REF!", "#REF"):
            raise FormulaError("#REF!", "Invalid reference")
        m = _A1_RE.match(cell_ref.replace('$', ''))
        if not m:
            # unknown name -> #NAME?
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", cell_ref):
                raise FormulaError("#NAME?", f"Unknown name: {cell_ref}")
            raise FormulaError("#REF!", f"Invalid reference: {cell_ref}")
        return _a1_to_coords(cell_ref.replace('$', ''))

    def _split_ref(self, ref: str, default_sheet: str) -> tuple[str, str]:
        if '!' in ref:
            sheet_part, cell_part = ref.split('!', 1)
            return sheet_part.strip("'"), cell_part
        return default_sheet, ref

    # dependency graph
    def _update_dependencies(self, cell_key: str, ast: ASTNode) -> None:
        for old_dep in self._reverse_deps[cell_key]:
            self._dependency_graph[old_dep].discard(cell_key)
        self._reverse_deps[cell_key].clear()
        deps = self._extract_references(ast, cell_key)
        for dep in deps:
            self._reverse_deps[cell_key].add(dep)
            self._dependency_graph[dep].add(cell_key)

    def _extract_references(self, node: ASTNode, current_cell: str) -> set[str]:
        refs: set[str] = set()
        if node.type == NodeType.REFERENCE:
            refs.add(self._normalize_ref_key(node.value, current_cell))
        elif node.type == NodeType.RANGE:
            sheet, range_ref = self._split_ref(node.value, current_cell.split('!')[0])
            refs.update(self._expand_range_keys(sheet, range_ref))
            refs.add(f"{sheet}!{range_ref}")
        for child in node.children:
            refs.update(self._extract_references(child, current_cell))
        return refs

    def _normalize_ref_key(self, ref: str, current_cell: str) -> str:
        sheet, cell_ref = self._split_ref(ref, current_cell.split('!')[0])
        try:
            r, c = _a1_to_coords(cell_ref.replace('$', ''))
            return f"{sheet}!{_coords_to_a1(r, c)}"
        except FormulaError:
            return ref

    def _expand_range_keys(self, sheet: str, range_ref: str) -> set[str]:
        keys: set[str] = set()
        parts = range_ref.split(':')
        if len(parts) != 2:
            return keys
        try:
            sr, sc = _a1_to_coords(parts[0].replace('$', ''))
            er, ec = _a1_to_coords(parts[1].replace('$', ''))
        except FormulaError:
            return keys
        for r in range(min(sr, er), max(sr, er) + 1):
            for c in range(min(sc, ec), max(sc, ec) + 1):
                keys.add(f"{sheet}!{_coords_to_a1(r, c)}")
        return keys

    def get_dependents(self, cell_key: str) -> set[str]:
        return self._dependency_graph.get(cell_key, set())

    def get_dependencies(self, cell_key: str) -> set[str]:
        return self._reverse_deps.get(cell_key, set())

    def recalculate(self, changed_cells: list[tuple[str, int, int]]) -> dict[str, Any]:
        """Recalculate dependents; returns { 'Sheet!A1': value }.

        Rebuilds the dependency graph from stored workbook formulas first, so
        this is correct regardless of which FormulaEngine instance recorded
        them, then re-evaluates in topological order. Results are persisted.
        """
        self._rebuild_dependencies()
        to_recalc: set[str] = set()
        for sheet, row, col in changed_cells:
            cell_key = f"{sheet}!{_coords_to_a1(row, col)}"
            to_recalc.update(self._get_all_dependents(cell_key))
        order = self._topological_sort(to_recalc)
        results: dict[str, Any] = {}
        for cell_key in order:
            sheet, coord = cell_key.split('!', 1)
            if sheet not in self.workbook.sheets:
                continue
            try:
                row, col = _a1_to_coords(coord)
            except FormulaError:
                continue
            formula = self.workbook.get_formula(sheet, row, col)
            if formula:
                value = self.evaluate(formula, sheet, row, col)
                stored = value.to_value() if isinstance(value, FormulaError) else value
                self.workbook.set_cell_value(sheet, row, col, stored)
                results[cell_key] = stored
        return results

    def _rebuild_dependencies(self) -> None:
        self._dependency_graph.clear()
        self._reverse_deps.clear()
        for sheet_name, sheet_formulas in self.workbook.formulas.items():
            for (r, c), formula in list(sheet_formulas.items()):
                cell_key = f"{sheet_name}!{_coords_to_a1(r, c)}"
                try:
                    ast = self.parser.parse(formula)
                except FormulaError:
                    continue
                self._update_dependencies(cell_key, ast)
        # also catch cells holding '=...' without a formulas-map entry
        for sheet_name, sheet in self.workbook.sheets.items():
            for (r, c), raw in list(sheet.cells.items()):
                if isinstance(raw, str) and raw.startswith('=') and (r, c) not in self.workbook.formulas.get(sheet_name, {}):
                    cell_key = f"{sheet_name}!{_coords_to_a1(r, c)}"
                    try:
                        ast = self.parser.parse(raw)
                    except FormulaError:
                        continue
                    self._update_dependencies(cell_key, ast)

    def _get_all_dependents(self, cell_key: str) -> set[str]:
        result: set[str] = set()
        queue: deque[str] = deque([cell_key])
        seen: set[str] = set()
        while queue:
            current = queue.popleft()
            if current in seen:
                continue
            seen.add(current)
            for dep in self._dependency_graph.get(current, []):
                if dep not in seen:
                    queue.append(dep)
            result.add(current)
        return result

    def _topological_sort(self, nodes: set[str]) -> list[str]:
        # We want dependencies evaluated first. _dependency_graph: dep -> dependents.
        # in_degree here = number of unsatisfied dependencies inside `nodes`.
        in_degree = {n: 0 for n in nodes}
        adj: dict[str, list[str]] = {n: [] for n in nodes}
        for node in nodes:
            for dependent in self._dependency_graph.get(node, []):
                if dependent in nodes:
                    adj[node].append(dependent)
                    in_degree[dependent] += 1
        queue: deque[str] = deque([n for n in nodes if in_degree[n] == 0])
        result: list[str] = []
        while queue:
            node = queue.popleft()
            result.append(node)
            for neighbor in adj[node]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)
        # cycles: append remaining
        for n in nodes:
            if n not in result:
                result.append(n)
        return result

    def _coords_to_a1(self, row: int, col: int) -> str:
        return _coords_to_a1(row, col)

    def _a1_to_coords(self, a1: str) -> tuple[int, int]:
        return _a1_to_coords(a1)

    def clear_cache(self) -> None:
        self._cache.clear()
        self._dependency_graph.clear()
        self._reverse_deps.clear()


# ── Workbook / Sheet ───────────────────────────────────────────────────────
class Sheet:
    def __init__(self, name: str):
        self.name = name
        self.cells: dict[tuple[int, int], Any] = {}

    def get_cell(self, row: int, col: int) -> Any:
        return self.cells.get((row, col))

    def set_cell(self, row: int, col: int, value: Any) -> None:
        self.cells[(row, col)] = value

    def get_range(self, start_row: int, start_col: int, end_row: int, end_col: int) -> list[list[Any]]:
        result = []
        for r in range(start_row, end_row + 1):
            row_data = []
            for c in range(start_col, end_col + 1):
                row_data.append(self.cells.get((r, c)))
            result.append(row_data)
        return result


class Workbook:
    def __init__(self):
        self.sheets: dict[str, Sheet] = {}
        self.formulas: dict[str, dict[tuple[int, int], str]] = defaultdict(dict)
        self.named_ranges: dict[str, str] = {}
        self.engine = FormulaEngine(self)
        self._create_sheet("Sheet1")

    def _create_sheet(self, name: str) -> 'Sheet':
        sheet = Sheet(name)
        self.sheets[name] = sheet
        return sheet

    def get_sheet(self, name: str) -> Optional['Sheet']:
        return self.sheets.get(name)

    def get_cell(self, sheet_name: str, row: int, col: int) -> Any:
        sheet = self.sheets.get(sheet_name)
        if sheet is None:
            return None
        raw = sheet.get_cell(row, col)
        # raw formula cells: return None for value; caller should use engine
        return raw

    def set_cell(self, sheet_name: str, row: int, col: int, value: Any) -> None:
        """Set a cell. A string starting with '=' is treated as a formula."""
        sheet = self.sheets.get(sheet_name) or self._create_sheet(sheet_name)
        sheet.set_cell(row, col, value)
        key = (row, col)
        if isinstance(value, str) and value.startswith('='):
            self.formulas[sheet_name][key] = value
        else:
            self.formulas[sheet_name].pop(key, None)

    # backwards-compatible alias used internally
    def set_cell_value(self, sheet_name: str, row: int, col: int, value: Any) -> None:
        sheet = self.sheets.get(sheet_name) or self._create_sheet(sheet_name)
        sheet.set_cell(row, col, value)
        self.formulas[sheet_name].pop((row, col), None)

    def get_formula(self, sheet_name: str, row: int, col: int) -> Optional[str]:
        formula = self.formulas.get(sheet_name, {}).get((row, col))
        if formula:
            return formula
        sheet = self.sheets.get(sheet_name)
        if sheet:
            raw = sheet.get_cell(row, col)
            if isinstance(raw, str) and raw.startswith('='):
                return raw
        return None

    def set_formula(self, sheet_name: str, row: int, col: int, formula: str) -> None:
        sheet = self.sheets.get(sheet_name) or self._create_sheet(sheet_name)
        sheet.set_cell(row, col, formula)
        self.formulas[sheet_name][(row, col)] = formula
        # evaluate now; errors are returned, not raised
        self.engine.evaluate(formula, sheet_name, row, col)

    def get_sheet_names(self) -> list[str]:
        return list(self.sheets.keys())


# backwards-compatible module-level helpers
FormulaContext._to_number_static = staticmethod(_to_number_lenient)  # type: ignore[attr-defined]
FormulaEngine._to_number_static = staticmethod(_to_number_lenient)   # type: ignore[attr-defined]
FormulaEngine._values_equal = staticmethod(_values_equal)            # type: ignore[attr-defined]
FormulaEngine._match_criteria = staticmethod(_match_criteria)       # type: ignore[attr-defined]
FormulaEngine._to_datetime = staticmethod(_to_datetime)             # type: ignore[attr-defined]
