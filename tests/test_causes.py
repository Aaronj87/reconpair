import os
import sys
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from checker.compare import compare
from checker.models import Document, LineItem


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


def test_tax_on_wrong_base_is_explained():
    # PO: 6% tax on subtotal only. Invoice: same lines, but freight added
    # and tax figured on subtotal plus freight.
    po = _doc("po", [_item("A", "Alpha", "10", "100.00")], "1000.00", "0", "60.00", "1060.00")
    inv = _doc("invoice", [_item("A", "Alpha", "10", "100.00")], "1000.00", "100.00", "66.00", "1166.00")
    result = compare(inv, po)
    tax_flags = [m for m in result.mismatches if m.kind == "tax"]
    assert len(tax_flags) == 1
    assert "wrong base" in tax_flags[0].explanation
    assert "$66.00" in tax_flags[0].explanation  # arithmetic shown


def test_round_number_total_difference_suggests_a_fee():
    po = _doc("po", [_item("A", "Alpha", "10", "100.00")], "1000.00", "0", "60.00", "1035.00")
    inv = _doc("invoice", [_item("A", "Alpha", "10", "100.00")], "1000.00", "0", "60.00", "1060.00")
    result = compare(inv, po)
    total_flags = [m for m in result.mismatches if m.kind == "total"]
    assert len(total_flags) == 1
    assert "round number" in total_flags[0].explanation
    assert "fee was added" in total_flags[0].explanation


def test_invoice_total_that_does_not_add_up():
    po = _doc("po", [_item("A", "Alpha", "10", "100.00")], "1000.00", "0", "60.00", "1060.00")
    inv = _doc("invoice", [_item("A", "Alpha", "10", "100.00")], "1000.00", "0", "60.00", "1090.00")
    result = compare(inv, po)
    total_flags = [m for m in result.mismatches if m.kind == "total"]
    assert len(total_flags) == 1
    assert "does not add up" in total_flags[0].explanation
