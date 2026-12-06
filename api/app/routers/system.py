from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Document, User
from ..schemas import Capability, Stats, SystemInfo, VendorCount
from ..services.docling import docling_available
from ..services.llm import ollama_available
from ..services.ocr import paddle_available, tesseract_available
from ..services.storage import disk_usage

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    db.execute(text("SELECT 1"))
    settings = get_settings()
    return {"status": "ok", "name": settings.app_name, "version": settings.app_version}


@router.get("/stats", response_model=Stats)
def stats(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Stats:
    counts = dict(db.query(Document.status, func.count(Document.id)).group_by(Document.status).all())
    month_start = date.today().replace(day=1)
    month_spend = (
        db.query(func.coalesce(func.sum(Document.total), 0))
        .filter(Document.doc_date >= month_start)
        .scalar()
        or 0
    )
    month_documents = (
        db.query(func.count(Document.id)).filter(Document.doc_date >= month_start).scalar() or 0
    )
    vendor_rows = (
        db.query(
            Document.vendor,
            func.count(Document.id),
            func.coalesce(func.sum(Document.total), 0),
        )
        .filter(Document.vendor.isnot(None), Document.vendor != "")
        .group_by(Document.vendor)
        .order_by(func.count(Document.id).desc())
        .limit(5)
        .all()
    )
    top_vendors = [
        VendorCount(vendor=vendor, count=count, total=round(float(total), 2))
        for vendor, count, total in vendor_rows
    ]
    return Stats(
        total_documents=sum(counts.values()),
        needs_review=counts.get("needs_review", 0),
        reviewed=counts.get("reviewed", 0),
        processing=counts.get("processing", 0) + counts.get("queued", 0),
        failed=counts.get("failed", 0),
        month_spend=round(float(month_spend), 2),
        month_documents=month_documents,
        currency=settings.default_currency,
        top_vendors=top_vendors,
    )


@router.get("/system/info", response_model=SystemInfo)
def system_info(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SystemInfo:
    ollama_up = settings.ollama_enabled and ollama_available(settings)
    capabilities = [
        Capability(
            name="Tesseract OCR",
            available=tesseract_available(),
            detail=(
                "Local OCR fallback is ready."
                if tesseract_available()
                else "Not installed. Rebuild the API image with OCR enabled or install the tesseract binary."
            ),
        ),
        Capability(
            name="PaddleOCR",
            available=paddle_available(),
            detail=(
                "PaddleOCR models run locally."
                if paddle_available()
                else "Optional. Build with INSTALL_AI=1 to enable PaddleOCR."
            ),
        ),
        Capability(
            name="Docling",
            available=docling_available(),
            detail=(
                "Layout and table extraction is available."
                if docling_available()
                else "Optional. Build with INSTALL_AI=1 to enable Docling."
            ),
        ),
        Capability(
            name="Ollama",
            available=ollama_up,
            detail=(
                f"Connected to {settings.ollama_base_url} using {settings.ollama_model}."
                if ollama_up
                else (
                    "Enabled but unreachable. Start Ollama and pull the configured model."
                    if settings.ollama_enabled
                    else "Disabled. Set OLLAMA_ENABLED=true to use a local LLM."
                )
            ),
        ),
        Capability(
            name="PostgreSQL",
            available=settings.database_url.startswith("postgresql"),
            detail=(
                "Documents are stored in PostgreSQL."
                if settings.database_url.startswith("postgresql")
                else "Using SQLite for local development. Docker uses PostgreSQL."
            ),
        ),
    ]
    return SystemInfo(
        name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        capabilities=capabilities,
        max_upload_mb=settings.max_upload_mb,
        session_days=settings.session_days,
        ollama_model=settings.ollama_model if settings.ollama_enabled else None,
        storage_bytes=disk_usage(settings),
        document_count=db.query(func.count(Document.id)).scalar() or 0,
    )
