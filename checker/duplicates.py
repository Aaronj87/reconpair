"""Duplicate invoice detection.

Duplicate payments are one of the most expensive quiet problems in
accounts payable. The same invoice gets entered twice, under the same
number or with the number typed slightly differently, and it gets paid
twice. This module keeps a small local history of every invoice that has
been checked and flags a new invoice when it matches a stored one:

- Exact duplicate: same vendor and same invoice number.
- Possible duplicate: same vendor, same total, and same date, but a
  different invoice number (the classic re-keyed duplicate).
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone


def _norm(text: str) -> str:
    return " ".join((text or "").lower().split())


class HistoryStore:
    def __init__(self, path: str):
        self.path = path
        self.records = []
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    self.records = json.load(fh)
            except (json.JSONDecodeError, OSError):
                self.records = []

    def find_duplicates(self, invoice) -> list:
        warnings = []
        vendor = _norm(invoice.vendor)
        for rec in self.records:
            if _norm(rec.get("vendor", "")) != vendor:
                continue
            if invoice.number and rec.get("number") == invoice.number:
                warnings.append(
                    {
                        "type": "exact",
                        "message": (
                            f"Exact duplicate: invoice {invoice.number} from {invoice.vendor} was "
                            f"already checked on {rec.get('checked_at', 'an earlier date')} "
                            f"(file {rec.get('source_name', 'unknown')}, total {rec.get('total')}). "
                            f"Paying this again would pay the same invoice twice."
                        ),
                        "matched": rec,
                    }
                )
            elif (
                rec.get("total") == str(invoice.total)
                and rec.get("date") == invoice.date
                and invoice.date
            ):
                warnings.append(
                    {
                        "type": "possible",
                        "message": (
                            f"Possible duplicate: {invoice.vendor} invoice {invoice.number} has the "
                            f"same total ({invoice.total}) and date ({invoice.date}) as invoice "
                            f"{rec.get('number')} checked on {rec.get('checked_at', 'an earlier date')}, "
                            f"but a different invoice number. This is the usual shape of a re-keyed "
                            f"duplicate. Check both before paying."
                        ),
                        "matched": rec,
                    }
                )
        return warnings

    def record(self, invoice) -> None:
        self.records.append(
            {
                "vendor": invoice.vendor,
                "number": invoice.number,
                "date": invoice.date,
                "total": str(invoice.total),
                "source_name": invoice.source_name,
                "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            }
        )
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(self.records, fh, indent=2)
