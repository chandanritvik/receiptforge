from __future__ import annotations

import math
from datetime import date
from decimal import Decimal, InvalidOperation

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from ..config import Settings, get_settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Document, LineItem, User, utcnow
from ..schemas import DocumentList, DocumentOut, DocumentStatus, DocumentUpdate, LineItemIn
from ..services.pipeline import process_document
from ..services.storage import UploadRejected, delete_file, path_for, save_upload

router = APIRouter(prefix="/api/documents", tags=["documents"])


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _get_document(db: Session, document_id: int) -> Document:
    document = (
        db.query(Document)
        .options(selectinload(Document.line_items))
        .filter(Document.id == document_id)
        .first()
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return document


def _decimal(value: float | None) -> Decimal | None:
    if value is None:
        return None
    try:
        parsed = Decimal(str(value))
    except InvalidOperation as exc:
        raise HTTPException(status_code=422, detail="Invalid amount.") from exc
    if not parsed.is_finite() or abs(parsed) > Decimal("1000000000"):
        raise HTTPException(status_code=422, detail="Amount is out of range.")
    return parsed


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def upload_document(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DocumentOut:
    try:
        stored = save_upload(file, settings)
    except UploadRejected as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    document = Document(
        owner_id=user.id,
        original_filename=stored.original_filename,
        stored_name=stored.stored_name,
        mime_type=stored.mime_type,
        size_bytes=stored.size_bytes,
        status="queued",
        currency=settings.default_currency,
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    background.add_task(process_document, document.id, settings)
    return DocumentOut.model_validate(document)


@router.get("", response_model=DocumentList)
def list_documents(
    q: str | None = Query(default=None, max_length=200),
    doc_status: DocumentStatus | None = Query(default=None, alias="status"),
    vendor: str | None = Query(default=None, max_length=120),
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentList:
    query = db.query(Document)
    if q and q.strip():
        pattern = f"%{_escape_like(q.strip())}%"
        query = query.filter(
            or_(
                Document.vendor.ilike(pattern, escape="\\"),
                Document.invoice_number.ilike(pattern, escape="\\"),
                Document.notes.ilike(pattern, escape="\\"),
                Document.raw_text.ilike(pattern, escape="\\"),
                Document.original_filename.ilike(pattern, escape="\\"),
                Document.category.ilike(pattern, escape="\\"),
            )
        )
    if doc_status:
        query = query.filter(Document.status == doc_status)
    if vendor:
        query = query.filter(Document.vendor.ilike(f"%{_escape_like(vendor)}%", escape="\\"))
    if date_from:
        query = query.filter(Document.doc_date >= date_from)
    if date_to:
        query = query.filter(Document.doc_date <= date_to)

    total = query.count()
    items = (
        query.options(selectinload(Document.line_items))
        .order_by(Document.created_at.desc(), Document.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    pages = max(1, math.ceil(total / page_size))
    return DocumentList(
        items=[DocumentOut.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages if total else 0,
    )


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: int,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentOut:
    return DocumentOut.model_validate(_get_document(db, document_id))


@router.get("/{document_id}/file")
def get_document_file(
    document_id: int,
    download: bool = False,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    document = _get_document(db, document_id)
    try:
        path = path_for(document.stored_name, settings)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Stored file not found.") from exc
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored file not found.")
    return FileResponse(
        path,
        media_type=document.mime_type,
        filename=document.original_filename,
        content_disposition_type="attachment" if download else "inline",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.patch("/{document_id}", response_model=DocumentOut)
def update_document(
    document_id: int,
    payload: DocumentUpdate,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentOut:
    document = _get_document(db, document_id)
    values = payload.model_dump(exclude_unset=True)
    line_items = values.pop("line_items", None)
    if values.get("status") not in (None, "needs_review", "reviewed"):
        raise HTTPException(
            status_code=422,
            detail="Only needs_review or reviewed can be set manually.",
        )

    for field_name in (
        "vendor",
        "doc_date",
        "invoice_number",
        "category",
        "notes",
    ):
        if field_name in values:
            setattr(document, field_name, values[field_name])
    if values.get("currency") is not None:
        document.currency = values["currency"]
    if values.get("status") is not None:
        document.status = values["status"]
    for field_name in ("subtotal", "tax", "total"):
        if field_name in values:
            setattr(document, field_name, _decimal(values[field_name]))

    if line_items is not None:
        document.line_items.clear()
        for index, raw in enumerate(line_items[:100]):
            item = LineItemIn.model_validate(raw)
            document.line_items.append(
                LineItem(
                    position=index,
                    description=item.description[:500],
                    quantity=_decimal(item.quantity),
                    unit_price=_decimal(item.unit_price),
                    amount=_decimal(item.amount),
                    tax_amount=_decimal(item.tax_amount),
                )
            )

    document.updated_at = utcnow()
    db.commit()
    db.refresh(document)
    return DocumentOut.model_validate(_get_document(db, document.id))


@router.post("/{document_id}/reprocess", response_model=DocumentOut)
def reprocess_document(
    document_id: int,
    background: BackgroundTasks,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DocumentOut:
    document = _get_document(db, document_id)
    document.status = "queued"
    document.error = None
    document.updated_at = utcnow()
    db.commit()
    background.add_task(process_document, document.id, settings)
    return DocumentOut.model_validate(_get_document(db, document.id))


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: int,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> None:
    document = _get_document(db, document_id)
    stored_name = document.stored_name
    db.delete(document)
    db.commit()
    delete_file(stored_name, settings)
