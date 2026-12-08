# ReconPair

Check an invoice against its purchase order before you pay it: line items, freight, tax, and totals compared, every mismatch flagged with a likely cause and the arithmetic shown, and nothing exported until a person reviews the flags.

![Python](https://img.shields.io/badge/python-3.12-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Language](https://img.shields.io/badge/language-Python-yellow)
[![CI](https://github.com/Aaronj87/reconpair/actions/workflows/ci.yml/badge.svg)](https://github.com/Aaronj87/reconpair/actions/workflows/ci.yml)

![ReconPair review page showing three mismatches with likely causes](docs/screenshots/02-review.png)

## Overview

Three-way matching is where accounts payable time goes: an invoice arrives, someone lines it up against the PO by eye, and the differences that slip through become overpayments, duplicate payments, and awkward vendor calls. ReconPair automates the comparison and, more importantly, the explanation. For each mismatch it shows the invoice value, the PO value, the difference, and a plain-language likely cause with the math: a unit price exactly 10% high looks like a surcharge folded into the price; a quantity short by exactly one case looks like a case that has not shipped; freight on the invoice with none on the PO is flagged as the most common reason totals drift.

It also watches for the expensive mistake: paying the same invoice twice. Every checked invoice is fingerprinted into a local history, and a repeat triggers an exact or near-duplicate warning before review.

ReconPair is a checker, not an AI guesser. Extraction and comparison are deterministic code (PDF text extraction plus structured parsing), so the same pair of documents always produces the same result, and every flag can be traced to the exact source lines in both documents.

## Key features

- **Line-by-line comparison**: price, quantity, freight, tax, and total mismatches between invoice and PO, matched by SKU with description fallback.
- **Likely-cause analysis**: each flag explains the probable reason with the arithmetic shown (percentage lifts, case-pack shortages, freight and tax differences, rounding).
- **Source line traceability**: every mismatch links to the exact lines in the invoice and the PO it came from.
- **Duplicate invoice detection**: exact and near-duplicate warnings from a local check history, so the same invoice is not paid twice.
- **Human review workflow**: each flag is accepted, marked corrected with a value, or dismissed. The corrected export reflects your decisions, and nothing is exported before review.
- **Exports**: corrected results as CSV, plus a PDF summary report.
- **PDF and CSV input**: PDFs with a text layer (via pdfplumber) and CSVs in the documented layout. Sample documents are bundled for both formats.
- **CLI included**: the same checker runs from the command line for scripting, with CSV and PDF outputs.
- **Fully local**: no accounts, no cloud calls, no telemetry. Documents are processed in memory and never uploaded anywhere.

## Installation and Quick Start

Requirements: Python 3.12 (CI uses 3.12) and Git. Dependencies: Flask and pdfplumber.

### Linux and macOS

```bash
git clone https://github.com/Aaronj87/reconpair.git
cd reconpair
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Or the launcher, which creates the virtualenv on first run:

```bash
bash run.sh
```

### Windows PowerShell

```powershell
git clone https://github.com/Aaronj87/reconpair.git
cd reconpair
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Or simply:

```powershell
.\run.ps1
```

Then open **http://127.0.0.1:5000** and click "Try the sample" to see a full review in seconds. The sample pair is fictional (Northgate Industrial Supply) and contains three planted mismatches.

### Environment variables

None. ReconPair has no configuration file, no API keys, and no optional integrations. The web app binds to 127.0.0.1 on port 5000.

## Using ReconPair

**Run a check.** On the home page, upload one invoice and one purchase order (PDF with a text layer, or CSV). You are taken straight to the review page.

**Review the flags.** Each mismatch shows its type, the item, both values, the difference, the likely cause with arithmetic, and a link to the source lines. Set each flag to Accepted, Corrected (with the corrected value), or Dismissed.

**Export.** Export the corrected result as CSV, or generate the PDF summary. Exports only happen from the review page, after a person has looked.

**Try the samples.** "Try the sample" loads the mismatching pair (price, quantity, and freight flags plus duplicate detection on a second run). "Try the clean sample" loads a pair that matches, to show what a clean review looks like.

**Use the CLI.**

```bash
python cli.py samples/invoice_sample.csv samples/po_sample.csv
python cli.py invoice.pdf po.pdf --export report.csv --pdf summary.pdf
```

The CLI records checked invoices in `data/history.json` for duplicate detection; use `--history` for a different file or `--no-history` to skip it.

## Screenshots

The home page with upload and sample options:

![Home](docs/screenshots/01-home.png)

A clean pair with no mismatches:

![Clean review](docs/screenshots/03-clean.png)

## Technology stack

- Python 3.12, Flask 3, pdfplumber for PDF text extraction
- Vanilla HTML templates (no frontend framework, no JavaScript required for the core flow)
- pytest for tests, GitHub Actions for CI

## Architecture

- `app.py` is the Flask web app (upload, review, export). `cli.py` is the command-line entry point over the same core.
- `checker/extract.py` loads PDFs and CSVs into the document model in `checker/models.py`. `checker/compare.py` matches lines and computes differences. `checker/causes.py` generates the likely-cause explanations.
- `checker/duplicates.py` maintains the local invoice history and duplicate detection. `checker/export.py` and `checker/pdfwrite.py` produce the CSV export and PDF summary.
- `samples/` holds the bundled fictional document pairs, and `tools/generate_sample_pdfs.py` regenerates the sample PDFs from the CSVs.

## Running the tests

```bash
python -m pytest -q
```

The suite (20 tests) covers extraction, comparison, cause generation, duplicate detection, and exports.

## Security and privacy

- **Local only**: binds to 127.0.0.1, no accounts, no network calls, no telemetry. Financial documents never leave the machine.
- **In-memory processing**: uploaded documents are parsed in memory for the check; the app does not keep copies of your invoices. The only persisted data is the duplicate-detection history (`data/history.json`, gitignored), which stores invoice fingerprints (vendor, number, total), not document contents.
- **Review before export**: no report or corrected file can be produced without a person opening the review page, by design.

## Current limitations

- One invoice against one PO per check; no batch processing or multi-PO invoices.
- PDFs must have a text layer. Scanned image PDFs need OCR first, which is not included.
- CSV input expects the documented column layout used by the samples.
- Likely causes are rule-based explanations of the arithmetic, not proof of what the vendor intended. They are written to speed up review, and the review step stays mandatory.
- Not integrated with any accounting system; exports are files, not postings.

## License

MIT. See [LICENSE](LICENSE).
