"""Local web UI for ReconPair, an invoice and PO mismatch checker.

Run:
    python app.py
Then open http://127.0.0.1:5000

Flow: upload a pair, review every flag on screen (with the likely cause
and the exact source lines behind it), mark each flag accepted, corrected,
or dismissed, and only then export. Nothing leaves the machine.
"""
from __future__ import annotations

import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, redirect, render_template, request, send_file, url_for
import io

from checker.compare import compare
from checker.duplicates import HistoryStore
from checker.export import result_to_csv, result_to_pdf_summary
from checker.extract import load_document, load_document_from_upload

BASE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(BASE, "samples")
HISTORY_PATH = os.path.join(BASE, "data", "history.json")

app = Flask(__name__)
CHECKS = {}  # check_id -> CheckResult (in memory, local tool)


def run_check(invoice, po):
    store = HistoryStore(HISTORY_PATH)
    result = compare(invoice, po)
    result.duplicates = store.find_duplicates(invoice)
    store.record(invoice)
    check_id = uuid.uuid4().hex[:12]
    CHECKS[check_id] = result
    return check_id


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/check", methods=["POST"])
def check():
    inv_file = request.files.get("invoice")
    po_file = request.files.get("po")
    if not inv_file or not po_file:
        return redirect(url_for("index"))
    invoice = load_document_from_upload(inv_file.filename, inv_file.read(), "invoice")
    po = load_document_from_upload(po_file.filename, po_file.read(), "po")
    check_id = run_check(invoice, po)
    return redirect(url_for("review", check_id=check_id))


@app.route("/sample")
def sample():
    invoice = load_document(os.path.join(SAMPLES, "invoice_sample.csv"), "invoice")
    po = load_document(os.path.join(SAMPLES, "po_sample.csv"), "po")
    return redirect(url_for("review", check_id=run_check(invoice, po)))


@app.route("/sample-clean")
def sample_clean():
    invoice = load_document(os.path.join(SAMPLES, "invoice_clean.csv"), "invoice")
    po = load_document(os.path.join(SAMPLES, "po_clean.csv"), "po")
    return redirect(url_for("review", check_id=run_check(invoice, po)))


@app.route("/review/<check_id>")
def review(check_id):
    result = CHECKS.get(check_id)
    if result is None:
        return redirect(url_for("index"))
    return render_template("review.html", result=result, check_id=check_id)


@app.route("/source/<check_id>/<int:index>")
def source(check_id, index):
    """Source line view: the exact extracted lines behind one mismatch."""
    result = CHECKS.get(check_id)
    if result is None or index >= len(result.mismatches):
        return {"error": "not found"}, 404
    m = result.mismatches[index]
    return {
        "kind": m.kind,
        "item_code": m.item_code,
        "invoice_source_lines": m.invoice_source_lines,
        "po_source_lines": m.po_source_lines,
    }


@app.route("/export/<check_id>", methods=["POST"])
def export(check_id):
    result = CHECKS.get(check_id)
    if result is None:
        return redirect(url_for("index"))
    # The review comes first: statuses are saved from the form before
    # anything is exported.
    for i, m in enumerate(result.mismatches):
        m.status = request.form.get(f"status_{i}", m.status)
        m.corrected_value = request.form.get(f"corrected_{i}", m.corrected_value)
    fmt = request.form.get("format", "csv")
    if fmt == "pdf":
        out_path = os.path.join(BASE, "data", f"summary-{check_id}.pdf")
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        result_to_pdf_summary(result, out_path)
        return send_file(out_path, as_attachment=True, download_name="reconpair-summary.pdf")
    csv_text = result_to_csv(result)
    return send_file(
        io.BytesIO(csv_text.encode("utf-8")),
        as_attachment=True,
        download_name="reconpair-report.csv",
        mimetype="text/csv",
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
