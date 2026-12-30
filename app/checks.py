"""The rules that decide what needs a look. Plain code: no database, no AI."""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

TOLERANCE = Decimal("0.01")


@dataclass(frozen=True)
class Line:
    quantity: Decimal | None
    unit_price: Decimal | None
    line_total: Decimal | None
    cost_code: str | None


def math_mismatch(line: Line) -> bool:
    """Quantity x unit price is not the line total. A missing number is missing_value's job."""
    if missing_value(line):
        return False
    return abs(line.quantity * line.unit_price - line.line_total) > TOLERANCE


def total_mismatch(lines: Iterable[Line], tax: Decimal | None, total: Decimal | None) -> bool:
    """Lines plus tax do not add up to the document total.

    False when the total or a line total is missing, because there is nothing to compare.
    Missing tax counts as zero, so a total that includes unread tax is still flagged.
    """
    line_totals = [line.line_total for line in lines]
    if total is None or None in line_totals:
        return False
    return abs(sum(line_totals, tax or Decimal("0")) - total) > TOLERANCE


def unmatched(line: Line, estimate_codes: Collection[str]) -> bool:
    return line.cost_code not in estimate_codes


def missing_value(line: Line) -> bool:
    return None in (line.quantity, line.unit_price, line.line_total)


def possible_duplicate(
    supplier: str | None,
    doc_number: str | None,
    earlier: Iterable[tuple[str | None, str | None]],
) -> bool:
    """`earlier` holds (supplier, doc_number) for the job's earlier documents."""
    this = (_normalize(supplier), _normalize(doc_number))
    if not all(this):
        return False
    return any((_normalize(s), _normalize(n)) == this for s, n in earlier)


def over_budget(
    lines: Iterable[Line],
    budgets: Mapping[str, Decimal],
    approved: Mapping[str, Decimal],
) -> dict[str, Decimal]:
    """Amount over budget for each cost code this document pushes over. Before tax."""
    spend: dict[str, Decimal] = {}
    for line in lines:
        if line.line_total is not None and line.cost_code in budgets:
            spend[line.cost_code] = spend.get(line.cost_code, Decimal("0")) + line.line_total

    over = {}
    for code, amount in spend.items():
        excess = approved.get(code, Decimal("0")) + amount - budgets[code]
        if excess > 0:
            over[code] = excess
    return over


def line_flags(line: Line, estimate_codes: Collection[str]) -> list[str]:
    flags = []
    if math_mismatch(line):
        flags.append("math_mismatch")
    if unmatched(line, estimate_codes):
        flags.append("unmatched")
    if missing_value(line):
        flags.append("missing_value")
    return flags


def can_approve(lines: Sequence[Line], estimate_codes: Collection[str]) -> bool:
    """Missing and unmatched lines must be fixed first. Other flags are warnings."""
    return bool(lines) and not any(
        missing_value(line) or unmatched(line, estimate_codes) for line in lines
    )


def _normalize(text: str | None) -> str:
    return " ".join((text or "").split()).casefold()
