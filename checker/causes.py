"""Likely-cause explanations for mismatches.

Anyone who has worked accounts payable or freight for a while knows most
mismatches are not random. The same few patterns show up again and again:

- Freight gets billed on the invoice when the PO had no freight on it.
- A shipment comes in short by exactly one case or one pallet, which points
  to a partial shipment rather than a counting error.
- Tax gets figured on the wrong base, usually the subtotal plus freight
  instead of the subtotal alone.
- A total lands off by a round number, which usually means a fee was added.
- A unit price goes up by a clean percentage, which usually means a
  surcharge was folded into the price instead of billed as its own line.

Each function below tests one of those patterns against the real numbers
and only claims the pattern when the arithmetic supports it. Every
explanation shows the arithmetic, so a reviewer can check it in seconds.
"""
from __future__ import annotations

import re
from decimal import Decimal

CENT = Decimal("0.01")


def fmt(value: Decimal) -> str:
    return f"${value:,.2f}"


def _close(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) <= CENT


def pack_size_from_description(description: str):
    """Pull a pack/case size out of a description like 'case of 6'."""
    m = re.search(r"(?:case|pack|box|pallet)\s*of\s*(\d+)", description or "", re.I)
    if m:
        return Decimal(m.group(1)), m.group(0)
    return None, None


def price_cause(inv_item, po_item) -> str:
    diff = inv_item.unit_price - po_item.unit_price
    qty = inv_item.quantity
    line_effect = diff * qty
    if po_item.unit_price > 0:
        pct = (diff / po_item.unit_price * 100).quantize(Decimal("0.1"))
        # A clean whole or half percentage lift points to a surcharge
        # folded into the unit price.
        if pct == pct.to_integral_value() or pct * 2 == (pct * 2).to_integral_value():
            if diff > 0:
                return (
                    f"Unit price is {fmt(inv_item.unit_price)} against {fmt(po_item.unit_price)} on the PO, "
                    f"exactly {pct}% higher. A clean percentage lift like this usually means a surcharge "
                    f"(fuel or materials) was folded into the unit price instead of billed as its own line. "
                    f"Arithmetic: {qty} units x {fmt(diff)} difference = {fmt(line_effect)} extra on this line."
                )
    return (
        f"Unit price differs by {fmt(diff)} per unit ({fmt(po_item.unit_price)} on the PO, "
        f"{fmt(inv_item.unit_price)} on the invoice). Arithmetic: {qty} units x {fmt(diff)} = "
        f"{fmt(line_effect)} difference on this line. No known surcharge pattern matches, so this "
        f"needs a look at the vendor's current price list or the quote for this order."
    )


def quantity_cause(inv_item, po_item) -> str:
    short = po_item.quantity - inv_item.quantity
    unit = inv_item.unit_price
    if short > 0:
        pack, pack_text = pack_size_from_description(po_item.description or inv_item.description)
        if pack and short == pack:
            return (
                f"Billed {inv_item.quantity} against {po_item.quantity} ordered, short exactly {short}, "
                f"which is one full case ({pack_text}). Short by exactly one shipping unit usually means "
                f"one case has not shipped yet or was left off the invoice, rather than a counting error. "
                f"Arithmetic: {short} units x {fmt(unit)} = {fmt(short * unit)} not billed on this line."
            )
        if po_item.quantity > 0 and inv_item.quantity * 2 == po_item.quantity:
            return (
                f"Billed {inv_item.quantity} against {po_item.quantity} ordered, exactly half. Half an order "
                f"usually means a split shipment where the second half has not been billed yet. "
                f"Arithmetic: {short} units x {fmt(unit)} = {fmt(short * unit)} not billed on this line."
            )
        return (
            f"Billed {inv_item.quantity} against {po_item.quantity} ordered, short {short}. "
            f"Arithmetic: {short} units x {fmt(unit)} = {fmt(short * unit)} not billed on this line. "
            f"The shortfall does not match a full case or a half shipment, so check the packing slip "
            f"against what was received."
        )
    over = inv_item.quantity - po_item.quantity
    return (
        f"Billed {inv_item.quantity} against {po_item.quantity} ordered, {over} over. "
        f"Arithmetic: {over} units x {fmt(unit)} = {fmt(over * unit)} billed above the PO on this line. "
        f"Overbilling by a full case or a duplicate line is the usual cause; check for the same item "
        f"billed twice."
    )


def freight_cause(inv_doc, po_doc) -> str:
    diff = inv_doc.freight - po_doc.freight
    if po_doc.freight == 0 and inv_doc.freight > 0:
        return (
            f"The invoice charges {fmt(inv_doc.freight)} freight and the PO shows no freight. "
            f"Freight billed on the invoice with none on the PO is the single most common reason an "
            f"invoice total lands above the PO total. Arithmetic: invoice total carries {fmt(diff)} "
            f"of freight the PO never included. Check the bill of lading or the carrier quote for "
            f"this shipment before paying it."
        )
    return (
        f"Freight differs by {fmt(diff)} (PO {fmt(po_doc.freight)}, invoice {fmt(inv_doc.freight)}). "
        f"Arithmetic: the freight difference alone moves the total by {fmt(diff)}. Compare the "
        f"carrier rate on the bill of lading with what was quoted."
    )


def tax_cause(inv_doc, po_doc, po_rate: Decimal) -> str:
    expected = (po_rate * inv_doc.subtotal).quantize(CENT)
    if inv_doc.freight > 0:
        wrong_base = (po_rate * (inv_doc.subtotal + inv_doc.freight)).quantize(CENT)
        if _close(inv_doc.tax, wrong_base) and not _close(inv_doc.tax, expected):
            return (
                f"Tax looks figured on the wrong base. At the PO tax rate of {po_rate * 100}%, tax on the "
                f"invoice subtotal of {fmt(inv_doc.subtotal)} should be {fmt(expected)}, but the invoice "
                f"charges {fmt(inv_doc.tax)}. That amount matches tax on subtotal plus freight: "
                f"{po_rate * 100}% x ({fmt(inv_doc.subtotal)} + {fmt(inv_doc.freight)}) = {fmt(wrong_base)}. "
                f"Freight was taxed when it should not have been."
            )
    return (
        f"Tax differs from what the PO rate gives. At the PO tax rate of {po_rate * 100}%, tax on the "
        f"invoice subtotal of {fmt(inv_doc.subtotal)} should be {fmt(expected)}, but the invoice charges "
        f"{fmt(inv_doc.tax)}, a difference of {fmt(inv_doc.tax - expected)}. No wrong-base pattern "
        f"matches, so check whether the vendor used a different rate or taxed a line that is exempt."
    )


def total_cause(unexplained: Decimal, inv_doc, po_doc) -> str:
    diff = inv_doc.total - po_doc.total
    if inv_doc.freight > 0 and _close(unexplained, inv_doc.freight - po_doc.freight):
        return (
            f"The unexplained part of the total difference is {fmt(unexplained)}, which exactly matches "
            f"the freight difference between the two documents (invoice freight {fmt(inv_doc.freight)}, "
            f"PO freight {fmt(po_doc.freight)}). Arithmetic: PO total {fmt(po_doc.total)} + freight "
            f"{fmt(unexplained)} = {fmt(po_doc.total + unexplained)}. The freight charge is the cause."
        )
    if unexplained != 0 and unexplained == unexplained.to_integral_value() and unexplained % 5 == 0:
        return (
            f"The unexplained part of the total difference is exactly {fmt(unexplained)}, a round number. "
            f"Totals that land off by a round amount usually mean a fee was added on the invoice "
            f"(handling, restocking, or a minimum order fee) that is not shown as its own line. "
            f"Arithmetic: invoice total {fmt(inv_doc.total)} - PO total {fmt(po_doc.total)} = {fmt(diff)}, "
            f"and {fmt(unexplained)} of that is not explained by any line, freight, or tax difference."
        )
    return (
        f"The total difference of {fmt(diff)} is not fully explained by the line, freight, and tax "
        f"differences; {fmt(unexplained)} is unaccounted for. Arithmetic: invoice total "
        f"{fmt(inv_doc.total)} - PO total {fmt(po_doc.total)} = {fmt(diff)}. Recheck the invoice "
        f"addition first, then look for a charge that is not itemized."
    )


def line_total_cause(inv_item, po_item) -> str:
    expected = (inv_item.quantity * inv_item.unit_price).quantize(CENT)
    return (
        f"Quantity and unit price match the PO, but the line total does not add up. "
        f"Arithmetic: {inv_item.quantity} x {fmt(inv_item.unit_price)} = {fmt(expected)}, and the "
        f"invoice shows {fmt(inv_item.line_total)}. This is a math error on the invoice line itself."
    )
