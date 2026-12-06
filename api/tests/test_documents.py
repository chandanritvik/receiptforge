from __future__ import annotations

from conftest import SAMPLE_RECEIPT, make_pdf, upload_receipt


def test_upload_pdf_auto_extracts_fields(auth_client):
    response = upload_receipt(auth_client)
    assert response.status_code == 201, response.text
    document_id = response.json()["id"]

    document = auth_client.get(f"/api/documents/{document_id}").json()
    assert document["status"] == "needs_review"
    assert document["vendor"] == "ACME COFFEE ROASTERS"
    assert document["doc_date"] == "2026-05-14"
    assert document["invoice_number"] == "INV-2026-0042"
    assert document["currency"] == "USD"
    assert document["subtotal"] == 29.0
    assert document["tax"] == 2.32
    assert document["total"] == 31.32
    assert len(document["line_items"]) == 2
    assert document["line_items"][0]["description"] == "Espresso Beans"
    assert document["line_items"][0]["quantity"] == 2.0
    assert document["line_items"][0]["amount"] == 25.0
    meta = document["extraction_meta"]
    assert meta["text_source"] == "pdf-text"
    assert meta["fields"]["total"] is True
    assert meta["confidence"] >= 0.8
    assert "ACME COFFEE ROASTERS" in document["raw_text"]


def test_uploaded_file_is_served_inline(auth_client):
    document_id = upload_receipt(auth_client).json()["id"]
    response = auth_client.get(f"/api/documents/{document_id}/file")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert response.headers["content-disposition"].startswith("inline")
    assert response.content.startswith(b"%PDF")

    download = auth_client.get(f"/api/documents/{document_id}/file?download=1")
    assert download.headers["content-disposition"].startswith("attachment")


def test_manual_review_corrections_and_line_items(auth_client):
    document_id = upload_receipt(auth_client).json()["id"]
    response = auth_client.patch(
        f"/api/documents/{document_id}",
        json={
            "vendor": "Northwind Traders",
            "doc_date": "2026-06-01",
            "currency": "EUR",
            "subtotal": 100,
            "tax": 20,
            "total": 120,
            "invoice_number": "NW-1",
            "category": "Office Supplies",
            "notes": "Reviewed by hand",
            "status": "reviewed",
            "line_items": [
                {"description": "Desk lamp", "quantity": 2, "unit_price": 50, "amount": 100}
            ],
        },
    )
    assert response.status_code == 200, response.text
    document = response.json()
    assert document["vendor"] == "Northwind Traders"
    assert document["total"] == 120.0
    assert document["status"] == "reviewed"
    assert len(document["line_items"]) == 1
    assert document["line_items"][0]["description"] == "Desk lamp"

    fetched = auth_client.get(f"/api/documents/{document_id}").json()
    assert fetched["notes"] == "Reviewed by hand"
    assert fetched["line_items"][0]["amount"] == 100.0


def test_cannot_manually_set_internal_status(auth_client):
    document_id = upload_receipt(auth_client).json()["id"]
    response = auth_client.patch(
        f"/api/documents/{document_id}", json={"status": "queued"}
    )
    assert response.status_code == 422
    assert auth_client.get(f"/api/documents/{document_id}").json()["status"] == "needs_review"


def test_search_filters_and_pagination(auth_client):
    first = upload_receipt(auth_client).json()["id"]
    upload_receipt(auth_client, name="second.pdf")
    auth_client.patch(f"/api/documents/{first}", json={"vendor": "Northwind Traders"})

    by_vendor = auth_client.get("/api/documents", params={"q": "northwind"}).json()
    assert by_vendor["total"] == 1
    assert by_vendor["items"][0]["id"] == first

    by_raw_text = auth_client.get("/api/documents", params={"q": "espresso"}).json()
    assert by_raw_text["total"] == 2

    by_status = auth_client.get("/api/documents", params={"status": "needs_review"}).json()
    assert by_status["total"] == 2

    paged = auth_client.get("/api/documents", params={"page_size": 1}).json()
    assert paged["total"] == 2
    assert paged["pages"] == 2
    assert len(paged["items"]) == 1

    no_match = auth_client.get("/api/documents", params={"q": "nothing-here"}).json()
    assert no_match["total"] == 0


def test_stats_endpoint(auth_client):
    upload_receipt(auth_client)
    stats = auth_client.get("/api/stats").json()
    assert stats["total_documents"] == 1
    assert stats["needs_review"] == 1
    assert stats["top_vendors"][0]["vendor"] == "ACME COFFEE ROASTERS"


def test_reprocess_and_delete(auth_client):
    document_id = upload_receipt(auth_client).json()["id"]
    reprocessed = auth_client.post(f"/api/documents/{document_id}/reprocess")
    assert reprocessed.status_code == 200
    assert reprocessed.json()["status"] in {"queued", "needs_review"}

    deleted = auth_client.delete(f"/api/documents/{document_id}")
    assert deleted.status_code == 204
    assert auth_client.get(f"/api/documents/{document_id}").status_code == 404


def test_rejects_unsupported_and_empty_uploads(auth_client):
    bad = auth_client.post(
        "/api/documents",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert bad.status_code == 415

    empty = auth_client.post(
        "/api/documents",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty.status_code == 415


def test_image_without_ocr_engine_needs_review(auth_client):
    png = (
        b"\x89PNG\r\n\x1a\n"
        b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00"
        b"\x90wS\xde\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    response = auth_client.post(
        "/api/documents",
        files={"file": ("scan.png", png, "image/png")},
    )
    assert response.status_code == 201, response.text
    document = auth_client.get(f"/api/documents/{response.json()['id']}").json()
    assert document["status"] == "needs_review"
    assert document["extraction_meta"]["ocr_engine"] == "none"
    assert document["extraction_meta"]["warnings"]


def test_pdf_without_text_and_no_ocr_is_still_reviewable(auth_client):
    pdf = make_pdf("")
    response = auth_client.post(
        "/api/documents",
        files={"file": ("blank.pdf", pdf, "application/pdf")},
    )
    assert response.status_code == 201
    document = auth_client.get(f"/api/documents/{response.json()['id']}").json()
    assert document["status"] == "needs_review"
    assert document["total"] is None
