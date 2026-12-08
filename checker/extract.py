"""Extraction of invoices and POs from CSV files and text-layer PDFs.

CSV layout (also what the PDF text layout mirrors):

    vendor,Northgate Industrial Supply
    document_number,INV-1001
    date,2026-11-15
    po_number,PO-5001
    item_code,description,quantity,unit_price,line_total
    WDG-100,Steel widget,10,25.00,250.00
    subtotal,570.00
    freight,0.00
    tax,34.20
    total,604.20

PDF text layout:

    Vendor: Northgate Industrial Supply
    Invoice Number: INV-1001
    Date: 2026-11-15
    PO Number: PO-5001
    WDG-100 | Steel widget | 10 | 25.00 | 250.00
    Subtotal: 570.00
    Freight: 0.00
    Tax: 34.20
    Total: 604.20

Every extracted value keeps the exact source line it came from, so the
review screen can show the real lines behind any flag.
"""
from __future__ import annotations

import csv
import io
import re

from .models import Document, LineItem, money

META_KEYS = {"vendor", "date", "po_number", "po_reference"}
NUMBER_KEYS = {"document_number", "invoice_number", "po_number_on_invoice"}
TOTAL_KEYS = {"subtotal", "freight", "shipping", "tax", "total", "grand_total"}


def _clean(text: str) -> str:
    return (text or "").strip()


def _parse_text_lines(lines, doc_type: str, source_name: str) -> Document:
    """Parse pipe-separated text lines (the PDF layout) into a Document."""
    doc = Document(doc_type=doc_type, source_name=source_name)
    item_re = re.compile(
        r"^(?P<code>[A-Za-z0-9\-]+)\s*\|\s*(?P<desc>.+?)\s*\|\s*"
        r"(?P<qty>[\d,]+(?:\.\d+)?)\s*\|\s*\$?(?P<price>[\d,]+(?:\.\d+)?)\s*\|\s*"
        r"\$?(?P<total>[\d,]+(?:\.\d+)?)\s*$"
    )
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        low = line.lower()
        m = re.match(r"^vendor\s*:\s*(.+)$", line, re.I)
        if m:
            doc.vendor = m.group(1).strip()
            continue
        m = re.match(r"^(?:invoice|po|document)\s*(?:number|no\.?)\s*:\s*(.+)$", line, re.I)
        if m and not doc.number:
            doc.number = m.group(1).strip()
            continue
        m = re.match(r"^po\s*(?:number|no\.?|reference)\s*:\s*(.+)$", line, re.I)
        if m:
            doc.po_reference = m.group(1).strip()
            continue
        m = re.match(r"^date\s*:\s*(.+)$", line, re.I)
        if m:
            doc.date = m.group(1).strip()
            continue
        m = re.match(r"^(subtotal|freight|shipping|tax|total)\s*:\s*\$?([\d,]+(?:\.\d+)?)\s*$", line, re.I)
        if m:
            label = m.group(1).lower()
            value = money(m.group(2))
            if label == "subtotal":
                doc.subtotal = value
            elif label in ("freight", "shipping"):
                doc.freight = value
            elif label == "tax":
                doc.tax = value
            elif label == "total":
                doc.total = value
            doc.totals_source_lines[label] = line
            continue
        m = item_re.match(line)
        if m:
            doc.items.append(
                LineItem(
                    item_code=m.group("code").strip(),
                    description=m.group("desc").strip(),
                    quantity=money(m.group("qty")),
                    unit_price=money(m.group("price")),
                    line_total=money(m.group("total")),
                    source_line=line,
                )
            )
            continue
        _ = low  # unrecognized lines are ignored but never invented
    return doc


def _parse_csv_text(text: str, doc_type: str, source_name: str) -> Document:
    doc = Document(doc_type=doc_type, source_name=source_name)
    raw_lines = text.splitlines()
    reader = csv.reader(io.StringIO(text))
    in_items = False
    for idx, row in enumerate(reader):
        if not row or all(not c.strip() for c in row):
            continue
        raw_line = raw_lines[idx] if idx < len(raw_lines) else ",".join(row)
        first = _clean(row[0]).lower()
        if first == "item_code":
            in_items = True
            continue
        if not in_items:
            if first == "vendor" and len(row) > 1:
                doc.vendor = _clean(row[1])
            elif first in ("document_number", "invoice_number", "number") and len(row) > 1:
                doc.number = _clean(row[1])
            elif first == "date" and len(row) > 1:
                doc.date = _clean(row[1])
            elif first in ("po_number", "po_reference") and len(row) > 1:
                if doc_type == "po" and not doc.number:
                    doc.number = _clean(row[1])
                else:
                    doc.po_reference = _clean(row[1])
            continue
        if first in TOTAL_KEYS and len(row) > 1:
            value = money(row[-1])
            if first == "subtotal":
                doc.subtotal = value
            elif first in ("freight", "shipping"):
                doc.freight = value
            elif first == "tax":
                doc.tax = value
            elif first in ("total", "grand_total"):
                doc.total = value
            doc.totals_source_lines[first] = raw_line
            continue
        if len(row) >= 5:
            doc.items.append(
                LineItem(
                    item_code=_clean(row[0]),
                    description=_clean(row[1]),
                    quantity=money(row[2]),
                    unit_price=money(row[3]),
                    line_total=money(row[4]),
                    source_line=raw_line,
                )
            )
    return doc


def extract_text_from_pdf(path_or_bytes) -> str:
    import pdfplumber

    if isinstance(path_or_bytes, (bytes, bytearray)):
        source = io.BytesIO(bytes(path_or_bytes))
    else:
        source = path_or_bytes
    text_parts = []
    with pdfplumber.open(source) as pdf:
        for page in pdf.pages:
            text_parts.append(page.extract_text() or "")
    return "\n".join(text_parts)


def load_document(path: str, doc_type: str) -> Document:
    lower = path.lower()
    if lower.endswith(".pdf"):
        text = extract_text_from_pdf(path)
        return _parse_text_lines(text.splitlines(), doc_type, path)
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return _parse_csv_text(fh.read(), doc_type, path)


def load_document_from_upload(filename: str, data: bytes, doc_type: str) -> Document:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        text = extract_text_from_pdf(data)
        return _parse_text_lines(text.splitlines(), doc_type, filename)
    return _parse_csv_text(data.decode("utf-8-sig"), doc_type, filename)
