from collections import defaultdict
from decimal import Decimal

import pdfplumber
import pytest

from scripts.make_samples import OUTPUT_DIR, write_pdf
from scripts.sample_data import ESTIMATE, SAMPLES

BUDGETS = {cost_code: budget for cost_code, _, budget in ESTIMATE}


def spend(*samples):
    totals = defaultdict(Decimal)
    for sample in samples:
        for line in sample.lines:
            if line.cost_code:
                totals[line.cost_code] += line.line_total
    return totals


def over_budget(*samples):
    return {
        code: amount - BUDGETS[code]
        for code, amount in spend(*samples).items()
        if amount > BUDGETS[code]
    }


def wrong_totals(sample):
    return [x for x in sample.lines if x.quantity * x.unit_price != x.line_total]


def test_only_sample_2_goes_over_budget():
    assert over_budget(SAMPLES[1]) == {"06-LUMBER": Decimal("1840.00")}
    assert over_budget(SAMPLES[0], SAMPLES[2], SAMPLES[3]) == {}


def test_only_sample_3_has_a_wrong_total_and_an_unknown_item():
    assert [len(wrong_totals(s)) for s in SAMPLES] == [0, 0, 1, 0]
    assert [sum(x.cost_code is None for x in s.lines) for s in SAMPLES] == [0, 0, 1, 0]


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s.filename)
def test_pdf_text_has_every_line(sample):
    with pdfplumber.open(OUTPUT_DIR / sample.filename) as pdf:
        text = "\n".join(page.extract_text() for page in pdf.pages)

    assert sample.supplier in text
    assert sample.doc_number in text
    for line in sample.lines:
        assert (
            f"{line.description} {line.quantity} {line.unit} "
            f"${line.unit_price:,.2f} ${line.line_total:,.2f}"
        ) in text
    assert f"Total ${sample.total:,.2f}" in text
    assert sample.note in text


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda s: s.filename)
def test_saved_pdf_matches_the_data(sample, tmp_path):
    assert write_pdf(sample, tmp_path).read_bytes() == (OUTPUT_DIR / sample.filename).read_bytes()
