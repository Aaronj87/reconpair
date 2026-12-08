# ReconPair

**An invoice and PO mismatch checker.** Upload one invoice and one purchase order. The checker compares the line
items, freight, tax, and totals, flags what does not match, and explains the
likely cause of each difference with the arithmetic shown. Nothing gets
exported until a person reviews the flags.

It runs locally. No accounts, no cloud, no sending anything anywhere.

> **A note on the name.** This project was renamed to **ReconPair** on
> 2026-12-08. It was built under the descriptive working title "Invoice
> and PO Mismatch Checker."

## Why this exists

Small operations and bookkeeping teams lose money in two quiet ways. They
pay invoices that do not match the PO, because checking every line by hand
is slow and boring. And they pay the same invoice twice, because it got
entered a second time with the number typed a little differently. This tool
does the line by line checking in seconds and keeps a history of every
invoice it has seen, so a repeat shows up as a warning instead of a second
payment.

## What makes it different

Plenty of tools can say two numbers differ. That is not worth much on its
own. This one tries to say why they differ, because in accounts payable most
mismatches follow the same few patterns, and naming the pattern tells the
reviewer where to look first.

### Likely cause explanations

Every flag comes with a plain language explanation and the math behind it.
The patterns it knows:

- **Freight billed that the PO never had.** The invoice total lands above
  the PO by the freight amount. This is the most common mismatch in freight
  and distribution work, and the fix is to check the bill of lading or the
  carrier quote, not to argue about the line items.
- **Short by exactly one case or one shipment.** When the billed quantity is
  short by exactly one case (the description says "case of 6" and the
  shortfall is 6), or by exactly half the order, it is almost never a
  counting error. One case has not shipped yet, or a split shipment has only
  been half billed.
- **Tax figured on the wrong base.** The vendor taxed the subtotal plus
  freight instead of the subtotal alone. The checker tests the invoice tax
  against both bases at the PO rate and says which one the vendor used.
- **Total off by a round number.** Totals that miss by exactly $25 or $50
  usually mean a fee was added that is not shown as its own line: handling,
  restocking, or a minimum order fee.
- **Unit price up by a clean percentage.** A price that rises by exactly
  10 percent usually means a fuel or materials surcharge was folded into
  the unit price instead of billed as a separate line.

Why these patterns exist: vendors bill the way their systems are set up,
carriers bill freight separately from goods, and warehouses ship in cases
and pallets, not in ones and twos. The mismatches land in the same shapes
because the work behind them runs in the same shapes. Someone who has spent
time in freight and AP has seen all five many times. This tool writes that
experience down as rules.

### Duplicate invoice detection

Every invoice checked is recorded in a small local history file
(`data/history.json`). A new invoice from the same vendor with the same
invoice number is flagged as an exact duplicate. Same vendor, same total,
and same date under a different number is flagged as a possible duplicate,
which is the usual shape of a re-keyed double entry.

### Source lines

Every extracted value keeps the exact line it came from. On the review
screen, each flag has a "Show lines" button that displays the real invoice
line and the real PO line behind the numbers. People do not trust a tool
they cannot check, and they should not have to. The same lines are available
from the `/source/<check>/<index>` endpoint and in the CSV export.

### Review before export

Tax and total differences that are fully explained by line and freight
differences are reported as a note, not stacked up as extra flags. The
reviewer marks each real flag accepted, corrected, or dismissed, and only
then exports. The tool never changes a financial record on its own.

## Setup

You need Python 3.10 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Run it

Web UI (upload, review, export). The launch script creates `.venv` if
needed, installs the requirements, and starts the app:

```bash
bash run.sh
```

On Windows, use PowerShell:

```powershell
.\run.ps1
```

Or run the app directly after Setup:

```bash
.venv/bin/python app.py
```

Then open http://127.0.0.1:5000. Running the app shows a web page titled
ReconPair with an upload form for one invoice file and one purchase order
file (PDF with a text layer, or CSV), a "Check for mismatches" button, and
links to run a sample pair with three planted mismatches or a clean pair
that should report zero. After a check, the review screen lists each flag
with its likely cause explanation and a "Show lines" view of the source
lines, and lets the reviewer mark flags before exporting.

Windows note: `bash run.sh` also works in WSL or Git Bash. In native
PowerShell, use `run.ps1` instead, which mirrors `run.sh` using a `.venv`
created with `py -m venv` / `python -m venv`.

Command line:

```bash
.venv/bin/python cli.py samples/invoice_sample.csv samples/po_sample.csv
.venv/bin/python cli.py invoice.pdf po.pdf --export report.csv --pdf summary.pdf
```

Run the sample invoice a second time, or run
`samples/invoice_duplicate.csv`, and you will see the duplicate warning.

## File formats

Invoices and POs are accepted as PDFs with a text layer, or as CSV files in
this layout:

```csv
vendor,Northgate Industrial Supply
document_number,INV-1001
date,2026-11-15
po_number,PO-5001
item_code,description,quantity,unit_price,line_total
WDG-100,Steel widget,10,25.00,250.00
subtotal,530.00
freight,60.00
tax,31.80
total,621.80
```

PDFs should carry the same information as text lines, with items written as
`CODE | Description | Qty | Unit Price | Line Total` and totals labeled
`Subtotal:`, `Freight:`, `Tax:`, and `Total:`. The sample PDFs in
`samples/` show the exact shape. Scanned image PDFs with no text layer are
not supported in this version.

## Samples

- `samples/invoice_sample.csv` and `samples/po_sample.csv`: three planted
  mismatches. A unit price lifted by exactly 10 percent (surcharge pattern),
  a quantity short by exactly one case of 6, and $60 of freight billed that
  the PO never had. The total difference of $17.60 is fully explained by
  those three, so no fourth flag is raised.
- `samples/invoice_clean.csv` and `samples/po_clean.csv`: a pair that
  matches exactly. Expected result: zero mismatches.
- `samples/invoice_duplicate.csv`: the sample invoice again, to demonstrate
  duplicate detection after the sample invoice has been checked once.
- PDF versions of the sample and clean pairs are included too.

## Tests

```bash
.venv/bin/python -m pytest tests/ -q
```

The tests cover extraction from CSV and PDF, the mismatch rules, each
cause pattern, duplicate detection, and both exports. The sample pair test
asserts exactly three flags, and the clean pair test asserts zero.

## What it does not do

No payments, no accounting system connection, no automatic sending, no
scanned document OCR. It checks a pair of documents and produces a report a
person can act on. That is the whole job.

## Layout

- `app.py`: local web UI (Flask)
- `cli.py`: command line interface
- `checker/extract.py`: CSV and PDF text extraction, with source lines kept
- `checker/compare.py`: line matching and mismatch rules
- `checker/causes.py`: the likely cause explanations
- `checker/duplicates.py`: duplicate history and detection
- `checker/export.py`: CSV export and one page PDF summary
- `samples/`: sample invoice and PO pairs, CSV and PDF
- `tests/`: pytest suite
