from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import SessionLocal
from ..models import Document, LineItem, utcnow
from .extractor import ExtractionError, extract_document
from .llm import extract_with_ollama
from .parser import (
    ParsedDocument,
    ParsedLineItem,
    extract_date,
    parse_document_text,
    parse_iso_date,
    parse_money,
)
from .storage import path_for

log = logging.getLogger(__name__)


def _decimal(value: object) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        try:
            parsed = Decimal(str(value))
        except Exception:
            return None
        if not parsed.is_finite() or abs(parsed) > Decimal("1000000000"):
            return None
        return parsed
    if isinstance(value, str):
        return parse_money(value)
    return None


def _text(value: object, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value[:limit] if value else None


def _merge_llm_fields(
    parsed: ParsedDocument, data: dict, settings: Settings
) -> ParsedDocument:
    vendor = _text(data.get("vendor"), 255)
    if vendor:
        parsed.vendor = vendor
    invoice_number = _text(data.get("invoice_number"), 120)
    if invoice_number:
        parsed.invoice_number = invoice_number
    category = _text(data.get("category"), 80)
    if category:
        parsed.category = category

    raw_date = data.get("date")
    llm_date: date | None = None
    if isinstance(raw_date, str):
        llm_date = parse_iso_date(raw_date) or extract_date(raw_date, settings.date_order)
    if llm_date:
        parsed.doc_date = llm_date

    currency = _text(data.get("currency"), 3)
    if currency and currency.upper().isalpha():
        parsed.currency = currency.upper()

    for field_name in ("subtotal", "tax", "total"):
        amount = _decimal(data.get(field_name))
        if amount is not None:
            setattr(parsed, field_name, amount)

    raw_items = data.get("line_items")
    if isinstance(raw_items, list) and raw_items:
        items: list[ParsedLineItem] = []
        for raw in raw_items[:100]:
            if not isinstance(raw, dict):
                continue
            description = _text(raw.get("description"), 500)
            if not description:
                continue
            items.append(
                ParsedLineItem(
                    description=description,
                    quantity=_decimal(raw.get("quantity")),
                    unit_price=_decimal(raw.get("unit_price")),
                    amount=_decimal(raw.get("amount")),
                    tax_amount=_decimal(raw.get("tax_amount")),
                )
            )
        if items:
            parsed.line_items = items

    parsed.fields_found = {
        "vendor": parsed.vendor is not None,
        "date": parsed.doc_date is not None,
        "total": parsed.total is not None,
        "tax": parsed.tax is not None,
        "invoice_number": parsed.invoice_number is not None,
        "currency": parsed.currency is not None,
        "line_items": bool(parsed.line_items),
    }
    return parsed


def _confidence(parsed: ParsedDocument, has_text: bool) -> float:
    found = sum(
        1
        for key in ("vendor", "date", "total", "tax", "invoice_number", "line_items")
        if parsed.fields_found.get(key)
    )
    base = 0.1 if has_text else 0.0
    return round(min(1.0, base + found / 6 * 0.85), 3)


def _apply_line_items(db: Session, document: Document, items: list[ParsedLineItem]) -> None:
    document.line_items.clear()
    for index, item in enumerate(items[:100]):
        document.line_items.append(
            LineItem(
                position=index,
                description=item.description[:500],
                quantity=item.quantity,
                unit_price=item.unit_price,
                amount=item.amount,
                tax_amount=item.tax_amount,
            )
        )


def process_document(document_id: int, settings: Settings | None = None) -> None:
    """Extract and persist fields for one document.

    Runs as a FastAPI background task. It deliberately owns its own database
    session so it does not depend on a request-scoped session.
    """
    settings = settings or get_settings()
    with SessionLocal() as db:
        document = db.get(Document, document_id)
        if document is None:
            return
        document.status = "processing"
        document.error = None
        db.commit()

        try:
            path = path_for(document.stored_name, settings)
            if not path.exists():
                raise ExtractionError("The stored file is missing from disk.")

            extraction = extract_document(path, document.mime_type, settings)
            parsed = parse_document_text(extraction.text, settings)
            parser_confidence = parsed.confidence

            llm_used = False
            if settings.ollama_enabled and extraction.text.strip():
                llm_data = extract_with_ollama(extraction.text, settings)
                if llm_data:
                    parsed = _merge_llm_fields(parsed, llm_data, settings)
                    llm_used = True

            document.vendor = parsed.vendor
            document.doc_date = parsed.doc_date
            document.currency = parsed.currency[:3]
            document.subtotal = parsed.subtotal
            document.tax = parsed.tax
            document.total = parsed.total
            document.invoice_number = parsed.invoice_number
            document.category = parsed.category
            document.raw_text = extraction.text[: settings.max_raw_text_chars]
            document.status = "needs_review"
            document.processed_at = utcnow()
            document.error = None
            _apply_line_items(db, document, parsed.line_items)

            meta = dict(extraction.meta)
            meta["confidence"] = _confidence(parsed, bool(extraction.text.strip()))
            meta["parser_confidence"] = parser_confidence
            meta["fields"] = parsed.fields_found
            meta["llm_used"] = llm_used
            meta["parser_warnings"] = parsed.warnings
            document.extraction_meta = meta
            db.commit()
            log.info(
                "Processed document %s via %s (confidence %.2f)",
                document_id,
                meta.get("text_source"),
                meta["confidence"],
            )
        except Exception as exc:
            db.rollback()
            log.exception("Processing failed for document %s", document_id)
            failed = db.get(Document, document_id)
            if failed is not None:
                failed.status = "failed"
                failed.error = str(exc)[:1000]
                failed.processed_at = utcnow()
                db.commit()
