from __future__ import annotations

import csv
import io

from conftest import upload_receipt


def read_csv(response) -> list[list[str]]:
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    text = response.content.decode("utf-8-sig")
    return list(csv.reader(io.StringIO(text)))


def test_generic_csv_export_contains_line_items(auth_client):
    upload_receipt(auth_client)
    rows = read_csv(auth_client.get("/api/exports/csv"))
    assert rows[0][0] == "Date"
    assert rows[0][1] == "Vendor"
    assert len(rows) == 3  # header + two line items
    assert rows[1][1] == "ACME COFFEE ROASTERS"
    assert rows[1][5] == "Espresso Beans"
    assert rows[1][8] == "25.00"


def test_quickbooks_and_xero_exports(auth_client):
    upload_receipt(auth_client)

    quickbooks = read_csv(auth_client.get("/api/exports/quickbooks"))
    assert quickbooks[0] == [
        "Date",
        "Payee",
        "Description",
        "Amount",
        "Tax",
        "Currency",
        "Invoice No.",
        "Category",
    ]
    assert len(quickbooks) == 2  # one expense row per document
    assert quickbooks[1][1] == "ACME COFFEE ROASTERS"
    assert quickbooks[1][2] == "Espresso Beans; Paper Filters"
    assert quickbooks[1][3] == "31.32"
    assert quickbooks[1][4] == "2.32"

    xero = read_csv(auth_client.get("/api/exports/xero"))
    assert xero[0][0] == "ContactName"
    assert xero[0][1] == "InvoiceNumber"
    assert xero[1][0] == "ACME COFFEE ROASTERS"
    assert xero[1][1] == "INV-2026-0042"
    assert xero[1][6] == "12.50"
    assert round(float(xero[1][9]) + float(xero[2][9]), 2) == 2.32


def test_export_blocks_spreadsheet_formula_injection(auth_client):
    document_id = upload_receipt(auth_client).json()["id"]
    auth_client.patch(
        f"/api/documents/{document_id}",
        json={"vendor": "=SUM(A1:A2)", "notes": "@malicious", "status": "reviewed"},
    )
    response = auth_client.get("/api/exports/csv")
    assert "'=SUM(A1:A2)" in response.text
    assert "'@malicious" in response.text


def test_export_date_filter_and_status(auth_client):
    upload_receipt(auth_client)
    empty = read_csv(
        auth_client.get("/api/exports/csv", params={"date_from": "2026-06-01"})
    )
    assert len(empty) == 1

    failed = read_csv(
        auth_client.get("/api/exports/csv", params={"status": "failed"})
    )
    assert len(failed) == 1


def test_unknown_export_format(auth_client):
    assert auth_client.get("/api/exports/pdf").status_code == 422
