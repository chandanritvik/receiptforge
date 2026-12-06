from __future__ import annotations

import csv
import io
from datetime import date
from decimal import Decimal

from fastapi import Response

from ..models import Document


def _money(value: Decimal | float | None) -> str:
    if value is None:
        return ""
    try:
        return f"{Decimal(str(value)):.2f}"
    except Exception:
        return ""


def _number(value: Decimal | float | None) -> str:
    if value is None:
        return ""
    try:
        return f"{Decimal(str(value)).normalize():f}"
    except Exception:
        return ""


def _safe(value: object) -> str:
    """Guard against spreadsheet formula injection in text fields."""
    if value is None:
        return ""
    text = str(value).replace("\r", " ").replace("\n", " ").strip()
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def _iso(value: date | None) -> str:
    return value.isoformat() if value else ""


def _item_rows(document: Document):
    if document.line_items:
        for item in document.line_items:
            yield {
                "description": item.description,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "amount": item.amount,
                "tax_amount": item.tax_amount,
            }
    else:
        yield {
            "description": document.notes or document.category or "Document",
            "quantity": None,
            "unit_price": None,
            "amount": document.total,
            "tax_amount": document.tax,
        }


def _allocate_tax(document: Document, items: list[dict]) -> list[Decimal | None]:
    """Spread a document-level tax amount across lines so imports don't double it."""
    if not items:
        return []
    if any(item["tax_amount"] is not None for item in items):
        return [item["tax_amount"] for item in items]
    tax = document.tax
    amounts = [item["amount"] for item in items]
    if tax is None or tax == 0 or any(amount is None for amount in amounts):
        return [None for _ in items]
    total = sum((amount for amount in amounts if amount is not None), Decimal("0"))
    if total == 0:
        return [None for _ in items]
    allocated: list[Decimal | None] = []
    running = Decimal("0")
    for index, amount in enumerate(amounts):
        if amount is None:
            allocated.append(None)
            continue
        if index == len(amounts) - 1:
            share = tax - running
        else:
            share = (tax * amount / total).quantize(Decimal("0.01"))
            running += share
        allocated.append(share)
    return allocated


def _write(rows: list[list[str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerows(rows)
    # UTF-8 BOM keeps Excel and QuickBooks happy with non-ASCII vendors.
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def build_generic_csv(documents: list[Document]) -> bytes:
    header = [
        "Date",
        "Vendor",
        "Invoice Number",
        "Currency",
        "Category",
        "Description",
        "Quantity",
        "Unit Price",
        "Line Amount",
        "Tax",
        "Document Total",
        "Status",
        "Notes",
    ]
    rows: list[list[str]] = [header]
    for document in documents:
        for item in _item_rows(document):
            rows.append(
                [
                    _iso(document.doc_date),
                    _safe(document.vendor),
                    _safe(document.invoice_number),
                    _safe(document.currency),
                    _safe(document.category),
                    _safe(item["description"]),
                    _number(item["quantity"]),
                    _money(item["unit_price"]),
                    _money(item["amount"]),
                    _money(document.tax),
                    _money(document.total),
                    _safe(document.status),
                    _safe(document.notes),
                ]
            )
    return _write(rows)


def build_quickbooks_csv(documents: list[Document]) -> bytes:
    # Columns map cleanly onto QuickBooks Online's expense/bill import wizard.
    header = [
        "Date",
        "Payee",
        "Description",
        "Amount",
        "Tax",
        "Currency",
        "Invoice No.",
        "Category",
    ]
    rows: list[list[str]] = [header]
    for document in documents:
        descriptions = [item["description"] for item in _item_rows(document) if item["description"]]
        # One row per document keeps a receipt a single expense transaction and
        # avoids repeating document-level tax on every line.
        rows.append(
            [
                _iso(document.doc_date),
                _safe(document.vendor),
                _safe("; ".join(descriptions) or document.notes),
                _money(document.total),
                _money(document.tax),
                _safe(document.currency),
                _safe(document.invoice_number),
                _safe(document.category),
            ]
        )
    return _write(rows)


def build_xero_csv(documents: list[Document]) -> bytes:
    # Xero bill import. AccountCode and TaxType are intentionally blank so the
    # importing organisation can map them during the import.
    header = [
        "ContactName",
        "InvoiceNumber",
        "InvoiceDate",
        "DueDate",
        "Description",
        "Quantity",
        "UnitAmount",
        "AccountCode",
        "TaxType",
        "TaxAmount",
        "Currency",
    ]
    rows: list[list[str]] = [header]
    for document in documents:
        items = list(_item_rows(document))
        taxes = _allocate_tax(document, items)
        for item, tax_share in zip(items, taxes):
            rows.append(
                [
                    _safe(document.vendor),
                    _safe(document.invoice_number),
                    _iso(document.doc_date),
                    "",
                    _safe(item["description"]),
                    _number(item["quantity"]),
                    _money(item["unit_price"] if item["unit_price"] is not None else item["amount"]),
                    "",
                    "",
                    _money(tax_share),
                    _safe(document.currency),
                ]
            )
    return _write(rows)


FORMATS = {
    "csv": ("receiptforge-export.csv", build_generic_csv),
    "quickbooks": ("receiptforge-quickbooks.csv", build_quickbooks_csv),
    "xero": ("receiptforge-xero.csv", build_xero_csv),
}


def csv_response(content: bytes, filename: str) -> Response:
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )
