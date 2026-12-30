from decimal import Decimal

import pytest

from app import checks
from scripts.sample_data import ESTIMATE, SAMPLES

CODES = {"LUMBER", "PAINT"}


def money(value):
    return None if value is None else Decimal(value)


def make_line(quantity="2", unit_price="10.00", line_total="20.00", cost_code="LUMBER"):
    return checks.Line(money(quantity), money(unit_price), money(line_total), cost_code)


# math_mismatch


@pytest.mark.parametrize(
    ("line_total", "expected"),
    [
        ("20.00", False),
        ("20.01", False),  # exactly one cent is allowed
        ("19.99", False),
        ("20.011", True),
        ("19.98", True),
        ("25.00", True),
    ],
)
def test_math_mismatch(line_total, expected):
    assert checks.math_mismatch(make_line(line_total=line_total)) is expected


def test_math_mismatch_uses_exact_decimals():
    # With floats, 3 x 0.1 is not 0.3.
    assert checks.math_mismatch(make_line("3", "0.1", "0.3")) is False


@pytest.mark.parametrize("field", ["quantity", "unit_price", "line_total"])
def test_math_mismatch_does_not_guess_a_missing_number(field):
    assert checks.math_mismatch(make_line(**{field: None})) is False


# total_mismatch


@pytest.mark.parametrize(
    ("tax", "total", "expected"),
    [
        ("3.00", "43.00", False),
        ("3.00", "43.01", False),
        ("3.00", "43.02", True),
        ("3.00", "42.98", True),
        ("0", "40.00", False),
        (None, "40.00", False),  # no tax printed, and the lines add up without it
        (None, "43.00", True),  # no tax printed, but something is unexplained
        ("3.00", None, False),  # nothing to compare with
    ],
)
def test_total_mismatch(tax, total, expected):
    lines = [make_line(), make_line()]

    assert checks.total_mismatch(lines, money(tax), money(total)) is expected


def test_total_mismatch_waits_for_missing_line_totals():
    lines = [make_line(), make_line(line_total=None)]

    assert checks.total_mismatch(lines, Decimal("0"), Decimal("100")) is False


# unmatched


@pytest.mark.parametrize(
    ("cost_code", "expected"), [("LUMBER", False), (None, True), ("", True), ("ROOFING", True)]
)
def test_unmatched(cost_code, expected):
    assert checks.unmatched(make_line(cost_code=cost_code), CODES) is expected


# missing_value


def test_missing_value_passes_a_complete_line():
    assert checks.missing_value(make_line()) is False


def test_missing_value_treats_zero_as_a_value():
    assert checks.missing_value(make_line("0", "0", "0")) is False


@pytest.mark.parametrize("field", ["quantity", "unit_price", "line_total"])
def test_missing_value_flags_each_missing_number(field):
    assert checks.missing_value(make_line(**{field: None})) is True


# possible_duplicate


@pytest.mark.parametrize(
    ("supplier", "doc_number", "expected"),
    [
        ("Cedar Ridge", "PO-1", True),
        (" cedar  ridge ", "po-1", True),  # case and spacing do not matter
        ("Cedar Ridge", "PO-2", False),
        ("Harbor Point", "PO-1", False),
        (None, "PO-1", False),
        ("Cedar Ridge", None, False),
    ],
)
def test_possible_duplicate(supplier, doc_number, expected):
    earlier = [("Harbor Point", "HP-9"), ("Cedar Ridge", "PO-1")]

    assert checks.possible_duplicate(supplier, doc_number, earlier) is expected


def test_possible_duplicate_never_matches_on_blanks():
    assert checks.possible_duplicate(None, None, [(None, None)]) is False
    assert checks.possible_duplicate("Cedar Ridge", " ", [("Cedar Ridge", " ")]) is False


# over_budget


@pytest.mark.parametrize(
    ("approved", "expected"),
    [
        ("0", {}),
        ("60.00", {}),  # exactly on budget is not over
        ("60.01", {"LUMBER": Decimal("0.01")}),
    ],
)
def test_over_budget_adds_approved_and_new_lines(approved, expected):
    lines = [make_line(), make_line()]

    result = checks.over_budget(lines, {"LUMBER": Decimal("100")}, {"LUMBER": Decimal(approved)})

    assert result == expected


def test_over_budget_checks_each_cost_code_on_its_own():
    lines = [make_line(cost_code="LUMBER"), make_line(cost_code="PAINT")]
    budgets = {"LUMBER": Decimal("5"), "PAINT": Decimal("500")}

    assert checks.over_budget(lines, budgets, {}) == {"LUMBER": Decimal("15.00")}


def test_over_budget_ignores_codes_this_document_does_not_use():
    budgets = {"LUMBER": Decimal("100"), "PAINT": Decimal("1")}

    assert checks.over_budget([make_line()], budgets, {"PAINT": Decimal("50")}) == {}


def test_over_budget_skips_lines_it_cannot_count():
    lines = [make_line(line_total=None), make_line(cost_code=None), make_line(cost_code="ROOFING")]

    assert checks.over_budget(lines, {"LUMBER": Decimal("0")}, {}) == {}


# line_flags and can_approve


def test_line_flags_lists_every_problem():
    assert checks.line_flags(make_line(), CODES) == []
    assert checks.line_flags(make_line(line_total="99", cost_code=None), CODES) == [
        "math_mismatch",
        "unmatched",
    ]
    assert checks.line_flags(make_line(quantity=None), CODES) == ["missing_value"]


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        (make_line(), True),
        (make_line(line_total="99"), True),  # wrong math is a warning, not a block
        (make_line(quantity=None), False),
        (make_line(cost_code=None), False),
    ],
)
def test_can_approve(line, expected):
    assert checks.can_approve([make_line(), line], CODES) is expected


def test_cannot_approve_a_document_with_no_lines():
    assert checks.can_approve([], CODES) is False


# The four demo documents, checked with nothing approved yet


@pytest.mark.parametrize(
    ("index", "flags", "over", "approvable"),
    [
        (0, [[], [], []], {}, True),
        (1, [[], [], []], {"06-LUMBER": Decimal("1840.00")}, True),
        (2, [[], ["math_mismatch"], ["unmatched"]], {}, False),
        (3, [[], [], []], {}, True),
    ],
)
def test_samples(index, flags, over, approvable):
    sample = SAMPLES[index]
    budgets = {code: budget for code, _, budget in ESTIMATE}
    lines = [
        checks.Line(x.quantity, x.unit_price, x.line_total, x.cost_code) for x in sample.lines
    ]

    assert [checks.line_flags(line, budgets) for line in lines] == flags
    assert checks.over_budget(lines, budgets, {}) == over
    assert checks.can_approve(lines, budgets) is approvable
    assert checks.total_mismatch(lines, sample.tax, sample.total) is False
