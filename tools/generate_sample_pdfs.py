"""Generate PDF versions of the sample documents.

Run once (the PDFs are committed to the repo):
    python tools/generate_sample_pdfs.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from checker.pdfwrite import write_text_pdf

HERE = os.path.join(os.path.dirname(__file__), "..", "samples")

PO_LINES = [
    "PURCHASE ORDER",
    "Vendor: Northgate Industrial Supply",
    "PO Number: PO-5001",
    "Date: 2026-11-10",
    "WDG-100 | Steel widget | 10 | 25.00 | 250.00",
    "BLT-200 | Hex bolt kit | 40 | 5.00 | 200.00",
    "GSK-300 | Gasket set, case of 6 | 12 | 10.00 | 120.00",
    "Subtotal: 570.00",
    "Freight: 0.00",
    "Tax: 34.20",
    "Total: 604.20",
]

INVOICE_LINES = [
    "INVOICE",
    "Vendor: Northgate Industrial Supply",
    "Invoice Number: INV-1001",
    "Date: 2026-11-15",
    "PO Number: PO-5001",
    "WDG-100 | Steel widget | 10 | 25.00 | 250.00",
    "BLT-200 | Hex bolt kit | 40 | 5.50 | 220.00",
    "GSK-300 | Gasket set, case of 6 | 6 | 10.00 | 60.00",
    "Subtotal: 530.00",
    "Freight: 60.00",
    "Tax: 31.80",
    "Total: 621.80",
]

PO_CLEAN_LINES = [
    "PURCHASE ORDER",
    "Vendor: Northgate Industrial Supply",
    "PO Number: PO-5002",
    "Date: 2026-11-18",
    "CPL-410 | Coupling | 8 | 12.50 | 100.00",
    "VLV-220 | Gate valve | 4 | 45.00 | 180.00",
    "Subtotal: 280.00",
    "Freight: 20.00",
    "Tax: 16.80",
    "Total: 316.80",
]

INVOICE_CLEAN_LINES = [
    "INVOICE",
    "Vendor: Northgate Industrial Supply",
    "Invoice Number: INV-1002",
    "Date: 2026-11-20",
    "PO Number: PO-5002",
    "CPL-410 | Coupling | 8 | 12.50 | 100.00",
    "VLV-220 | Gate valve | 4 | 45.00 | 180.00",
    "Subtotal: 280.00",
    "Freight: 20.00",
    "Tax: 16.80",
    "Total: 316.80",
]

if __name__ == "__main__":
    write_text_pdf(os.path.join(HERE, "po_sample.pdf"), PO_LINES)
    write_text_pdf(os.path.join(HERE, "invoice_sample.pdf"), INVOICE_LINES)
    write_text_pdf(os.path.join(HERE, "po_clean.pdf"), PO_CLEAN_LINES)
    write_text_pdf(os.path.join(HERE, "invoice_clean.pdf"), INVOICE_CLEAN_LINES)
    print("Sample PDFs written to", os.path.abspath(HERE))
