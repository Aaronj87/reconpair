"""Comparison engine: match lines, flag mismatches, explain totals.

Tax and total are checked the way a person in AP would check them. A tax
or total difference that is fully explained by line and freight
differences is reported as a reconciliation note, not a flag. Only the
unexplained part becomes a mismatch, so a pair with three real problems
produces three flags, not six.
"""
from __future__ import annotations

import difflib
from decimal import Decimal

from . import causes
from .models import CheckResult, Mismatch

CENT = Decimal("0.01")


def _norm(text: str) -> str:
    return " ".join((text or "").lower().split())


def match_items(invoice, po):
    """Return (matched pairs, extra invoice items, missing PO items).

    Matching is by item code first, then by description similarity.
    Each pair carries a confidence score.
    """
    pairs = []
    used_po = set()
    extra = []
    for inv_item in invoice.items:
        match = None
        confidence = 0.0
        for i, po_item in enumerate(po.items):
            if i in used_po:
                continue
            if inv_item.item_code and inv_item.item_code == po_item.item_code:
                match, confidence = po_item, 1.0
                used_po.add(i)
                break
        if match is None:
            best, best_ratio = None, 0.0
            for i, po_item in enumerate(po.items):
                if i in used_po:
                    continue
                ratio = difflib.SequenceMatcher(
                    None, _norm(inv_item.description), _norm(po_item.description)
                ).ratio()
                if ratio > best_ratio:
                    best, best_ratio = po_item, ratio
            if best is not None and best_ratio >= 0.6:
                match, confidence = best, round(best_ratio, 2)
                used_po.add(po.items.index(best))
        if match is None:
            extra.append(inv_item)
        else:
            pairs.append((inv_item, match, confidence))
    missing = [po_item for i, po_item in enumerate(po.items) if i not in used_po]
    return pairs, extra, missing


def compare(invoice, po) -> CheckResult:
    result = CheckResult(invoice=invoice, po=po)
    pairs, extra, missing = match_items(invoice, po)

    for inv_item, po_item, confidence in pairs:
        if inv_item.quantity != po_item.quantity:
            result.mismatches.append(
                Mismatch(
                    kind="quantity",
                    item_code=po_item.item_code or inv_item.item_code,
                    description=po_item.description,
                    invoice_value=str(inv_item.quantity),
                    po_value=str(po_item.quantity),
                    difference=str(inv_item.quantity - po_item.quantity),
                    explanation=causes.quantity_cause(inv_item, po_item),
                    confidence=confidence,
                    invoice_source_lines=[inv_item.source_line] if inv_item.source_line else [],
                    po_source_lines=[po_item.source_line] if po_item.source_line else [],
                )
            )
        if inv_item.unit_price != po_item.unit_price:
            result.mismatches.append(
                Mismatch(
                    kind="price",
                    item_code=po_item.item_code or inv_item.item_code,
                    description=po_item.description,
                    invoice_value=causes.fmt(inv_item.unit_price),
                    po_value=causes.fmt(po_item.unit_price),
                    difference=causes.fmt(inv_item.unit_price - po_item.unit_price),
                    explanation=causes.price_cause(inv_item, po_item),
                    confidence=confidence,
                    invoice_source_lines=[inv_item.source_line] if inv_item.source_line else [],
                    po_source_lines=[po_item.source_line] if po_item.source_line else [],
                )
            )
        if (
            inv_item.quantity == po_item.quantity
            and inv_item.unit_price == po_item.unit_price
            and inv_item.line_total != po_item.line_total
        ):
            result.mismatches.append(
                Mismatch(
                    kind="line_total",
                    item_code=po_item.item_code or inv_item.item_code,
                    description=po_item.description,
                    invoice_value=causes.fmt(inv_item.line_total),
                    po_value=causes.fmt(po_item.line_total),
                    difference=causes.fmt(inv_item.line_total - po_item.line_total),
                    explanation=causes.line_total_cause(inv_item, po_item),
                    confidence=confidence,
                    invoice_source_lines=[inv_item.source_line] if inv_item.source_line else [],
                    po_source_lines=[po_item.source_line] if po_item.source_line else [],
                )
            )

    for inv_item in extra:
        result.mismatches.append(
            Mismatch(
                kind="extra_line",
                item_code=inv_item.item_code,
                description=inv_item.description,
                invoice_value=causes.fmt(inv_item.line_total),
                po_value="not on PO",
                difference=causes.fmt(inv_item.line_total),
                explanation=(
                    f"This line is billed on the invoice but does not appear on the PO. "
                    f"Arithmetic: it adds {causes.fmt(inv_item.line_total)} to the invoice that the "
                    f"PO never authorized."
                ),
                invoice_source_lines=[inv_item.source_line] if inv_item.source_line else [],
            )
        )
    for po_item in missing:
        result.mismatches.append(
            Mismatch(
                kind="missing_line",
                item_code=po_item.item_code,
                description=po_item.description,
                invoice_value="not billed",
                po_value=causes.fmt(po_item.line_total),
                difference=causes.fmt(-po_item.line_total),
                explanation=(
                    f"This line is on the PO but was not billed on the invoice. Arithmetic: "
                    f"{causes.fmt(po_item.line_total)} of ordered goods has no matching invoice line. "
                    f"It may ship and bill later, or it may have been dropped from the order."
                ),
                po_source_lines=[po_item.source_line] if po_item.source_line else [],
            )
        )

    if invoice.freight != po.freight:
        result.mismatches.append(
            Mismatch(
                kind="freight",
                description="Freight / shipping",
                invoice_value=causes.fmt(invoice.freight),
                po_value=causes.fmt(po.freight),
                difference=causes.fmt(invoice.freight - po.freight),
                explanation=causes.freight_cause(invoice, po),
                invoice_source_lines=[invoice.totals_source_lines["freight"]]
                if invoice.totals_source_lines.get("freight")
                else [],
                po_source_lines=[po.totals_source_lines["freight"]]
                if po.totals_source_lines.get("freight")
                else [],
            )
        )

    # Tax: flag only when the invoice tax is wrong for its own subtotal
    # at the PO rate, not merely different because the lines differ.
    if po.subtotal > 0 and po.tax > 0:
        po_rate = po.tax / po.subtotal
        expected_tax = (po_rate * invoice.subtotal).quantize(CENT)
        if abs(invoice.tax - expected_tax) > CENT:
            result.mismatches.append(
                Mismatch(
                    kind="tax",
                    description="Tax",
                    invoice_value=causes.fmt(invoice.tax),
                    po_value=causes.fmt(po.tax),
                    difference=causes.fmt(invoice.tax - po.tax),
                    explanation=causes.tax_cause(invoice, po, po_rate),
                    invoice_source_lines=[invoice.totals_source_lines["tax"]]
                    if invoice.totals_source_lines.get("tax")
                    else [],
                    po_source_lines=[po.totals_source_lines["tax"]]
                    if po.totals_source_lines.get("tax")
                    else [],
                )
            )

    # Total: flag only the unexplained part.
    total_diff = invoice.total - po.total
    explained = (
        (invoice.subtotal - po.subtotal)
        + (invoice.freight - po.freight)
        + (invoice.tax - po.tax)
    )
    unexplained = total_diff - explained
    # Internal consistency of the invoice itself.
    inv_adds_up = invoice.subtotal + invoice.freight + invoice.tax
    if abs(invoice.total - inv_adds_up) > CENT:
        unexplained = invoice.total - inv_adds_up
        result.mismatches.append(
            Mismatch(
                kind="total",
                description="Grand total",
                invoice_value=causes.fmt(invoice.total),
                po_value=causes.fmt(po.total),
                difference=causes.fmt(total_diff),
                explanation=(
                    f"The invoice total does not add up from its own numbers. Arithmetic: subtotal "
                    f"{causes.fmt(invoice.subtotal)} + freight {causes.fmt(invoice.freight)} + tax "
                    f"{causes.fmt(invoice.tax)} = {causes.fmt(inv_adds_up)}, but the invoice states "
                    f"{causes.fmt(invoice.total)}, off by {causes.fmt(unexplained)}."
                ),
                invoice_source_lines=[invoice.totals_source_lines["total"]]
                if invoice.totals_source_lines.get("total")
                else [],
                po_source_lines=[po.totals_source_lines["total"]]
                if po.totals_source_lines.get("total")
                else [],
            )
        )
    elif abs(unexplained) > CENT:
        result.mismatches.append(
            Mismatch(
                kind="total",
                description="Grand total",
                invoice_value=causes.fmt(invoice.total),
                po_value=causes.fmt(po.total),
                difference=causes.fmt(total_diff),
                explanation=causes.total_cause(unexplained, invoice, po),
                invoice_source_lines=[invoice.totals_source_lines["total"]]
                if invoice.totals_source_lines.get("total")
                else [],
                po_source_lines=[po.totals_source_lines["total"]]
                if po.totals_source_lines.get("total")
                else [],
            )
        )
    elif total_diff != 0:
        result.notes.append(
            f"Total difference of {causes.fmt(total_diff)} is fully explained by the line, "
            f"freight, and tax differences above (lines {causes.fmt(invoice.subtotal - po.subtotal)}, "
            f"freight {causes.fmt(invoice.freight - po.freight)}, tax "
            f"{causes.fmt(invoice.tax - po.tax)}). No separate total flag was raised."
        )
    return result
