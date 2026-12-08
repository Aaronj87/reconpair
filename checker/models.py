"""Data models for ReconPair."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal


def money(value) -> Decimal:
    """Convert a string/number to a Decimal money value."""
    if value is None or value == "":
        return Decimal("0")
    return Decimal(str(value).replace(",", "").replace("$", "").strip())


@dataclass
class LineItem:
    item_code: str
    description: str
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal
    source_line: str = ""  # exact line this item was extracted from

    def to_dict(self):
        return {
            "item_code": self.item_code,
            "description": self.description,
            "quantity": str(self.quantity),
            "unit_price": str(self.unit_price),
            "line_total": str(self.line_total),
            "source_line": self.source_line,
        }


@dataclass
class Document:
    doc_type: str  # "invoice" or "po"
    vendor: str = ""
    number: str = ""  # invoice number or PO number
    date: str = ""
    po_reference: str = ""  # PO number named on an invoice
    items: list = field(default_factory=list)  # list[LineItem]
    subtotal: Decimal = Decimal("0")
    freight: Decimal = Decimal("0")
    tax: Decimal = Decimal("0")
    total: Decimal = Decimal("0")
    totals_source_lines: dict = field(default_factory=dict)  # label -> raw line
    source_name: str = ""

    def totals_lines(self):
        return [v for v in self.totals_source_lines.values() if v]


@dataclass
class Mismatch:
    kind: str  # price, quantity, line_total, missing_line, extra_line, freight, tax, total
    item_code: str = ""
    description: str = ""
    invoice_value: str = ""
    po_value: str = ""
    difference: str = ""
    explanation: str = ""
    confidence: float = 1.0
    invoice_source_lines: list = field(default_factory=list)
    po_source_lines: list = field(default_factory=list)
    status: str = "pending"  # pending, accepted, corrected, dismissed
    corrected_value: str = ""

    def to_dict(self):
        return {
            "kind": self.kind,
            "item_code": self.item_code,
            "description": self.description,
            "invoice_value": self.invoice_value,
            "po_value": self.po_value,
            "difference": self.difference,
            "explanation": self.explanation,
            "confidence": self.confidence,
            "invoice_source_lines": self.invoice_source_lines,
            "po_source_lines": self.po_source_lines,
            "status": self.status,
            "corrected_value": self.corrected_value,
        }


@dataclass
class CheckResult:
    invoice: Document
    po: Document
    mismatches: list = field(default_factory=list)  # list[Mismatch]
    notes: list = field(default_factory=list)  # reconciliation notes, not flags
    duplicates: list = field(default_factory=list)  # duplicate warnings (dicts)
