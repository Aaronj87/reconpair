import os
import sys
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from checker.compare import compare
from checker.extract import load_document
from checker.models import Document, LineItem

BASE = os.path.join(os.path.dirname(__file__), "..")
SAMPLES = os.path.join(BASE, "samples")


def _load(name, kind):
    return load_document(os.path.join(SAMPLES, name), kind)


def test_sample_pair_finds_exactly_three_planted_mismatches():
    result = compare(_load("invoice_sample.csv", "invoice"), _load("po_sample.csv", "po"))
    kinds = sorted(m.kind for m in result.mismatches)
    assert kinds == ["freight", "price", "quantity"], kinds


def test_sample_mismatch_details_and_causes():
    result = compare(_load("invoice_sample.csv", "invoice"), _load("po_sample.csv", "po"))
    by_kind = {m.kind: m for m in result.mismatches}

    price = by_kind["price"]
    assert price.item_code == "BLT-200"
    assert price.invoice_value == "$5.50"
    assert price.po_value == "$5.00"
    assert "10.0%" in price.explanation  # surcharge pattern, with arithmetic
    assert "$20.00" in price.explanation

    qty = by_kind["quantity"]
    assert qty.item_code == "GSK-300"
    assert qty.invoice_value == "6"
    assert qty.po_value == "12"
    assert "one full case" in qty.explanation  # short by exactly one case of 6
    assert "$60.00" in qty.explanation

    freight = by_kind["freight"]
    assert freight.invoice_value == "$60.00"
    assert freight.po_value == "$0.00"
    assert "no freight" in freight.explanation


def test_sample_total_difference_is_explained_not_flagged():
    result = compare(_load("invoice_sample.csv", "invoice"), _load("po_sample.csv", "po"))
    assert all(m.kind != "total" for m in result.mismatches)
    assert any("fully explained" in note for note in result.notes)


def test_clean_pair_has_zero_mismatches():
    result = compare(_load("invoice_clean.csv", "invoice"), _load("po_clean.csv", "po"))
    assert result.mismatches == []


def test_every_sample_mismatch_has_source_lines():
    result = compare(_load("invoice_sample.csv", "invoice"), _load("po_sample.csv", "po"))
    for m in result.mismatches:
        assert m.invoice_source_lines, m.kind
        assert m.po_source_lines, m.kind


def _doc(doc_type, items, subtotal, freight, tax, total):
    doc = Document(doc_type=doc_type, vendor="Test Vendor", number="X1")
    doc.items = items
    doc.subtotal = Decimal(subtotal)
    doc.freight = Decimal(freight)
    doc.tax = Decimal(tax)
    doc.total = Decimal(total)
    return doc


def _item(code, desc, qty, price):
    q, p = Decimal(qty), Decimal(price)
    return LineItem(code, desc, q, p, q * p, source_line=f"{code} line")


def test_missing_and_extra_lines():
    po = _doc("po", [_item("A", "Alpha", "1", "10.00")], "10.00", "0", "0.60", "10.60")
    inv = _doc("invoice", [_item("B", "Beta", "1", "10.00")], "10.00", "0", "0.60", "10.60")
    result = compare(inv, po)
    kinds = sorted(m.kind for m in result.mismatches)
    assert kinds == ["extra_line", "missing_line"]


def test_line_total_math_error():
    po = _doc("po", [_item("A", "Alpha", "2", "10.00")], "20.00", "0", "1.20", "21.20")
    bad = _item("A", "Alpha", "2", "10.00")
    bad.line_total = Decimal("25.00")
    inv = _doc("invoice", [bad], "25.00", "0", "1.50", "26.50")
    result = compare(inv, po)
    assert any(m.kind == "line_total" for m in result.mismatches)


def test_description_matching_without_codes():
    po_item = LineItem("", "Steel widget heavy duty", Decimal("2"), Decimal("10.00"), Decimal("20.00"), "po line")
    inv_item = LineItem("", "Steel widget heavy duty", Decimal("2"), Decimal("11.00"), Decimal("22.00"), "inv line")
    po = _doc("po", [po_item], "20.00", "0", "1.20", "21.20")
    inv = _doc("invoice", [inv_item], "22.00", "0", "1.32", "23.32")
    result = compare(inv, po)
    assert len(result.mismatches) == 1
    assert result.mismatches[0].kind == "price"
    assert result.mismatches[0].confidence >= 0.6
