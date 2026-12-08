"""Command line interface.

Usage:
    python cli.py samples/invoice_sample.csv samples/po_sample.csv
    python cli.py invoice.pdf po.pdf --export report.csv --pdf summary.pdf

The invoice is recorded in the duplicate history (data/history.json by
default) after it is checked, and checked against that history first.
Use --history to point at a different history file, or --no-history to
skip duplicate detection.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from checker.compare import compare
from checker.duplicates import HistoryStore
from checker.export import result_to_csv, result_to_pdf_summary
from checker.extract import load_document

BASE = os.path.dirname(os.path.abspath(__file__))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="ReconPair: check an invoice against a purchase order and flag mismatches")
    parser.add_argument("invoice", help="Invoice file (PDF with text layer, or CSV)")
    parser.add_argument("po", help="Purchase order file (PDF with text layer, or CSV)")
    parser.add_argument("--export", help="Write the results CSV to this path")
    parser.add_argument("--pdf", help="Write a one-page PDF summary to this path")
    parser.add_argument(
        "--history",
        default=os.path.join(BASE, "data", "history.json"),
        help="Duplicate history file (default data/history.json)",
    )
    parser.add_argument("--no-history", action="store_true", help="Skip duplicate detection")
    args = parser.parse_args(argv)

    invoice = load_document(args.invoice, "invoice")
    po = load_document(args.po, "po")
    result = compare(invoice, po)

    if not args.no_history:
        store = HistoryStore(args.history)
        result.duplicates = store.find_duplicates(invoice)
        store.record(invoice)

    print(f"Invoice {invoice.number} ({invoice.source_name}) vs PO {po.number} ({po.source_name})")
    print(f"Vendor: {invoice.vendor}   Invoice total: {invoice.total}   PO total: {po.total}")
    print()
    for warning in result.duplicates:
        print(f"DUPLICATE WARNING [{warning['type']}]: {warning['message']}")
        print()
    if not result.mismatches:
        print("No mismatches found. The invoice matches the PO.")
    for i, m in enumerate(result.mismatches, start=1):
        print(f"{i}. {m.kind.upper()}  {m.item_code}  {m.description}".rstrip())
        print(f"   Invoice: {m.invoice_value}   PO: {m.po_value}   Difference: {m.difference}")
        print(f"   Likely cause: {m.explanation}")
        if m.invoice_source_lines:
            print(f"   Invoice line: {m.invoice_source_lines[0]}")
        if m.po_source_lines:
            print(f"   PO line: {m.po_source_lines[0]}")
        print()
    for note in result.notes:
        print(f"Note: {note}")
    print(f"\nTotal mismatches: {len(result.mismatches)}")

    if args.export:
        with open(args.export, "w", newline="", encoding="utf-8") as fh:
            fh.write(result_to_csv(result))
        print(f"CSV written to {args.export}")
    if args.pdf:
        result_to_pdf_summary(result, args.pdf)
        print(f"PDF summary written to {args.pdf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
