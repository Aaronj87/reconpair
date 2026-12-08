"""Exports: reviewed results as CSV, and a one-page PDF summary."""
from __future__ import annotations

import csv
import io
import textwrap

from .pdfwrite import write_text_pdf

CSV_FIELDS = [
    "kind",
    "item_code",
    "description",
    "invoice_value",
    "po_value",
    "difference",
    "likely_cause",
    "status",
    "corrected_value",
    "invoice_source_lines",
    "po_source_lines",
]


def result_to_csv(result) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_FIELDS)
    writer.writeheader()
    for m in result.mismatches:
        writer.writerow(
            {
                "kind": m.kind,
                "item_code": m.item_code,
                "description": m.description,
                "invoice_value": m.invoice_value,
                "po_value": m.po_value,
                "difference": m.difference,
                "likely_cause": m.explanation,
                "status": m.status,
                "corrected_value": m.corrected_value,
                "invoice_source_lines": " // ".join(m.invoice_source_lines),
                "po_source_lines": " // ".join(m.po_source_lines),
            }
        )
    return buf.getvalue()


def result_to_pdf_summary(result, path: str) -> None:
    inv, po = result.invoice, result.po
    lines = [
        "ReconPair: Invoice and PO Mismatch Summary",
        "",
        f"Vendor: {inv.vendor}",
        f"Invoice: {inv.number} dated {inv.date}   PO: {po.number}",
        f"Invoice total: {inv.total}   PO total: {po.total}",
        f"Mismatches found: {len(result.mismatches)}",
        "",
    ]
    for warning in result.duplicates:
        for wrapped in textwrap.wrap("DUPLICATE WARNING: " + warning["message"], 88):
            lines.append(wrapped)
        lines.append("")
    for i, m in enumerate(result.mismatches, start=1):
        lines.append(
            f"{i}. {m.kind.upper()}  {m.item_code}  {m.description}".strip()
        )
        lines.append(
            f"   Invoice: {m.invoice_value}   PO: {m.po_value}   Difference: {m.difference}"
            f"   Status: {m.status}"
        )
        for wrapped in textwrap.wrap("Likely cause: " + m.explanation, 88):
            lines.append("   " + wrapped)
        lines.append("")
    for note in result.notes:
        for wrapped in textwrap.wrap("Note: " + note, 88):
            lines.append(wrapped)
        lines.append("")
    if not result.mismatches:
        lines.append("No mismatches found. The invoice matches the PO.")
    lines = lines[:48]  # keep it to one page
    write_text_pdf(path, lines, title="ReconPair mismatch summary")
