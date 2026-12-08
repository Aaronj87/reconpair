import os
import sys
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from checker.extract import load_document
from checker.pdfwrite import write_text_pdf

BASE = os.path.join(os.path.dirname(__file__), "..")
SAMPLES = os.path.join(BASE, "samples")


def test_extract_sample_invoice_csv():
    doc = load_document(os.path.join(SAMPLES, "invoice_sample.csv"), "invoice")
    assert doc.vendor == "Northgate Industrial Supply"
    assert doc.number == "INV-1001"
    assert doc.po_reference == "PO-5001"
    assert doc.date == "2026-11-15"
    assert len(doc.items) == 3
    assert doc.subtotal == Decimal("530.00")
    assert doc.freight == Decimal("60.00")
    assert doc.tax == Decimal("31.80")
    assert doc.total == Decimal("621.80")
    bolt = [i for i in doc.items if i.item_code == "BLT-200"][0]
    assert bolt.unit_price == Decimal("5.50")
    assert "BLT-200" in bolt.source_line  # source line kept for the review screen


def test_extract_sample_po_csv():
    doc = load_document(os.path.join(SAMPLES, "po_sample.csv"), "po")
    assert doc.number == "PO-5001"
    assert len(doc.items) == 3
    assert doc.total == Decimal("604.20")


def test_extract_pdf_round_trip(tmp_path):
    pdf_path = str(tmp_path / "invoice.pdf")
    write_text_pdf(
        pdf_path,
        [
            "INVOICE",
            "Vendor: Northgate Industrial Supply",
            "Invoice Number: INV-1001",
            "Date: 2026-11-15",
            "PO Number: PO-5001",
            "WDG-100 | Steel widget | 10 | 25.00 | 250.00",
            "Subtotal: 250.00",
            "Freight: 0.00",
            "Tax: 15.00",
            "Total: 265.00",
        ],
    )
    doc = load_document(pdf_path, "invoice")
    assert doc.vendor == "Northgate Industrial Supply"
    assert doc.number == "INV-1001"
    assert len(doc.items) == 1
    assert doc.items[0].item_code == "WDG-100"
    assert doc.total == Decimal("265.00")
    assert "WDG-100" in doc.items[0].source_line
