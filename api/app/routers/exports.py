from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user
from ..models import Document, User
from ..schemas import DocumentStatus
from ..services.exporters import FORMATS, csv_response

router = APIRouter(prefix="/api/exports", tags=["exports"])


@router.get("/{export_format}")
def export_documents(
    export_format: Literal["csv", "quickbooks", "xero"],
    date_from: date | None = None,
    date_to: date | None = None,
    doc_status: DocumentStatus | None = Query(default=None, alias="status"),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if export_format not in FORMATS:
        raise HTTPException(status_code=404, detail="Unknown export format.")
    query = db.query(Document).options(selectinload(Document.line_items))
    if doc_status:
        query = query.filter(Document.status == doc_status)
    else:
        query = query.filter(Document.status != "failed")
    if date_from:
        query = query.filter(Document.doc_date >= date_from)
    if date_to:
        query = query.filter(Document.doc_date <= date_to)
    documents = query.order_by(Document.doc_date.asc(), Document.id.asc()).all()
    filename, builder = FORMATS[export_format]
    return csv_response(builder(documents), filename)
