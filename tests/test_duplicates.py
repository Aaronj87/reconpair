import os
import sys
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from checker.duplicates import HistoryStore
from checker.models import Document


def _invoice(number, date, total, vendor="Northgate Industrial Supply"):
    doc = Document(doc_type="invoice", vendor=vendor, number=number, date=date)
    doc.total = Decimal(total)
    doc.source_name = f"{number}.csv"
    return doc


def test_exact_duplicate_same_vendor_and_number(tmp_path):
    store = HistoryStore(str(tmp_path / "history.json"))
    store.record(_invoice("INV-1001", "2026-11-15", "621.80"))
    warnings = store.find_duplicates(_invoice("INV-1001", "2026-11-15", "621.80"))
    assert len(warnings) == 1
    assert warnings[0]["type"] == "exact"


def test_possible_duplicate_same_total_and_date_new_number(tmp_path):
    store = HistoryStore(str(tmp_path / "history.json"))
    store.record(_invoice("INV-1001", "2026-11-15", "621.80"))
    warnings = store.find_duplicates(_invoice("INV-1001-A", "2026-11-15", "621.80"))
    assert len(warnings) == 1
    assert warnings[0]["type"] == "possible"


def test_no_duplicate_for_different_invoice(tmp_path):
    store = HistoryStore(str(tmp_path / "history.json"))
    store.record(_invoice("INV-1001", "2026-11-15", "621.80"))
    assert store.find_duplicates(_invoice("INV-2000", "2026-12-01", "50.00")) == []


def test_history_persists_between_runs(tmp_path):
    path = str(tmp_path / "history.json")
    HistoryStore(path).record(_invoice("INV-1001", "2026-11-15", "621.80"))
    reopened = HistoryStore(path)
    assert len(reopened.find_duplicates(_invoice("INV-1001", "2026-11-15", "621.80"))) == 1
