from __future__ import annotations

import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

DocumentStatus = Literal["queued", "processing", "needs_review", "reviewed", "failed"]


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=200)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL_RE.fullmatch(value):
            raise ValueError("Enter a valid email address")
        return value


class SetupRequest(Credentials):
    name: str = Field(default="", max_length=120)
    password: str = Field(min_length=8, max_length=200)

    @field_validator("password")
    @classmethod
    def _password_strength(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters")
        return value


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    name: str
    created_at: datetime


class AuthStatus(BaseModel):
    setup_required: bool
    user: UserOut | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


class LineItemIn(BaseModel):
    description: str = Field(default="", max_length=500)
    quantity: float | None = None
    unit_price: float | None = None
    amount: float | None = None
    tax_amount: float | None = None


class LineItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    description: str
    quantity: float | None
    unit_price: float | None
    amount: float | None
    tax_amount: float | None


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    original_filename: str
    mime_type: str
    size_bytes: int
    status: DocumentStatus
    vendor: str | None
    doc_date: date | None
    currency: str
    subtotal: float | None
    tax: float | None
    total: float | None
    invoice_number: str | None
    category: str | None
    notes: str | None
    raw_text: str | None
    extraction_meta: dict | None
    error: str | None
    created_at: datetime
    updated_at: datetime
    processed_at: datetime | None
    line_items: list[LineItemOut] = Field(default_factory=list)


class DocumentUpdate(BaseModel):
    vendor: str | None = Field(default=None, max_length=255)
    doc_date: date | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    subtotal: float | None = None
    tax: float | None = None
    total: float | None = None
    invoice_number: str | None = Field(default=None, max_length=120)
    category: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=10_000)
    status: DocumentStatus | None = None
    line_items: list[LineItemIn] | None = None

    @field_validator("currency")
    @classmethod
    def _currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.upper().strip()
        if not re.fullmatch(r"[A-Z]{3}", value):
            raise ValueError("Currency must be a three-letter ISO code")
        return value


class DocumentList(BaseModel):
    items: list[DocumentOut]
    total: int
    page: int
    page_size: int
    pages: int


class VendorCount(BaseModel):
    vendor: str
    count: int
    total: float


class Stats(BaseModel):
    total_documents: int
    needs_review: int
    reviewed: int
    processing: int
    failed: int
    month_spend: float
    month_documents: int
    currency: str
    top_vendors: list[VendorCount]


class Capability(BaseModel):
    name: str
    available: bool
    detail: str


class SystemInfo(BaseModel):
    name: str
    version: str
    environment: str
    capabilities: list[Capability]
    max_upload_mb: int
    session_days: int
    ollama_model: str | None = None
    storage_bytes: int
    document_count: int
