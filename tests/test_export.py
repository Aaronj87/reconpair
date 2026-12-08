import csv
import io
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from checker.compare import compare
from checker.export import result_to_csv, result_to_pdf_summary
from checker.extract import load_document

BASE = os.path.join(os.path.dirname(__file__), "..")
SAMPLES = os.path.join(BASE, "samples")


def _sample_result():
    inv = load_document(os.path.join(SAMPLES, "invoice_sample.csv"), "invoice")
    po = load_document(os.path.join(SAMPLES, "po_sample.csv"), "po")
    return compare(inv, po)


def test_csv_export_matches_review_data():
    result = _sample_result()
    rows = list(csv.DictReader(io.StringIO(result_to_csv(result))))
    assert len(rows) == 3
    kinds = sorted(r["kind"] for r in rows)
    assert kinds == ["freight", "price", "quantity"]
    price = [r for r in rows if r["kind"] == "price"][0]
    assert price["invoice_value"] == "$5.50"
    assert price["po_value"] == "$5.00"
    assert "10.0%" in price["likely_cause"]
    assert "BLT-200" in price["invoice_source_lines"]


def test_pdf_summary_is_a_real_pdf(tmp_path):
    result = _sample_result()
    out = str(tmp_path / "summary.pdf")
    result_to_pdf_summary(result, out)
    with open(out, "rb") as fh:
        assert fh.read(5) == b"%PDF-"
