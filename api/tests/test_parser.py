from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.config import Settings
from app.services.parser import (
    extract_date,
    extract_invoice_number,
    extract_line_items,
    parse_document_text,
    parse_money,
)
from app.services.storage import UploadRejected, detect_type, save_upload
from conftest import SAMPLE_RECEIPT


def settings(**overrides) -> Settings:
    values = {"default_currency": "USD", "date_order": "auto"}
    values.update(overrides)
    return Settings(**values)


def test_money_parsing_variants():
    assert parse_money("$1,234.56") == Decimal("1234.56")
    assert parse_money("1.234,56") == Decimal("1234.56")
    assert parse_money("€ 42,00") == Decimal("42.00")
    assert parse_money("-5.00") == Decimal("-5.00")
    assert parse_money("not money") is None
    # A money token must not start in the middle of another number.
    from app.services.parser import MONEY_AT_END

    assert MONEY_AT_END.search("Monitor arm 2 79.50 159.00").group("amount") == "159.00"


def test_full_receipt_heuristics():
    parsed = parse_document_text(SAMPLE_RECEIPT, settings())
    assert parsed.vendor == "ACME COFFEE ROASTERS"
    assert parsed.doc_date == date(2026, 5, 14)
    assert parsed.invoice_number == "INV-2026-0042"
    assert parsed.subtotal == Decimal("29.00")
    assert parsed.tax == Decimal("2.32")
    assert parsed.total == Decimal("31.32")
    assert parsed.category == "Meals"
    assert len(parsed.line_items) == 2
    assert parsed.line_items[0].description == "Espresso Beans"
    assert parsed.line_items[0].quantity == Decimal("2")
    assert parsed.fields_found["total"] is True
    assert parsed.confidence > 0.8


def test_date_order_override():
    text = "Vendor\nDate: 05/06/2026\nTotal 10.00"
    assert extract_date(text, "auto") == date(2026, 5, 6)
    assert extract_date(text, "dmy") == date(2026, 6, 5)
    assert extract_date(text, "mdy") == date(2026, 5, 6)


def test_unambiguous_day_first_date():
    assert extract_date("Date: 25/06/2026", "auto") == date(2026, 6, 25)


def test_invoice_number_rejects_dates():
    assert extract_invoice_number("Invoice No: INV-99") == "INV-99"
    assert extract_invoice_number("Invoice date: 2026-05-01") is None


def test_line_items_without_header():
    items = extract_line_items(
        ["Coffee beans 2 x 12.50 25.00", "Filters 4.00", "Total 29.00"]
    )
    assert len(items) == 2
    assert items[0].quantity == Decimal("2")
    assert items[0].unit_price == Decimal("12.50")
    assert items[0].amount == Decimal("25.00")


def test_line_items_with_collapsed_column_spacing():
    items = extract_line_items(
        [
            "Description Qty Unit Amount",
            "Standing desk 1 420.00 420.00",
            "Monitor arm 2 79.50 159.00",
            "Total 724.79",
        ]
    )
    assert [item.description for item in items] == ["Standing desk", "Monitor arm"]
    assert items[0].quantity == Decimal("1")
    assert items[0].unit_price == Decimal("420.00")
    assert items[1].amount == Decimal("159.00")


def test_empty_document_has_warning():
    parsed = parse_document_text("", settings())
    assert parsed.total is None
    assert parsed.confidence == 0
    assert parsed.warnings


def test_detect_type_by_magic_bytes():
    assert detect_type(b"%PDF-1.7")[0] == "pdf"
    assert detect_type(b"\x89PNG\r\n\x1a\nrest")[0] == "png"
    assert detect_type(b"\xff\xd8\xff\xe0rest")[0] == "jpg"
    assert detect_type(b"RIFF\x00\x00\x00\x00WEBP")[0] == "webp"
    assert detect_type(b"hello") is None


def test_upload_size_limit_and_cleanup(tmp_path):
    from io import BytesIO

    from starlette.datastructures import UploadFile

    configuration = Settings(upload_dir=tmp_path / "uploads", max_upload_mb=1)
    upload = UploadFile(
        filename="big.pdf",
        file=BytesIO(b"%PDF-1.7" + b"x" * (2 * 1024 * 1024)),
    )
    try:
        save_upload(upload, configuration)
    except UploadRejected as exc:
        assert exc.status_code == 413
    else:
        raise AssertionError("oversized upload should have been rejected")
    assert list((tmp_path / "uploads").glob("*")) == []
