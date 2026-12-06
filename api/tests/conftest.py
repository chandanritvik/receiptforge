from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import pytest

_TEST_ROOT = Path(tempfile.mkdtemp(prefix="receiptforge-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_ROOT / 'test.db'}"
os.environ["UPLOAD_DIR"] = str(_TEST_ROOT / "uploads")
os.environ["ENVIRONMENT"] = "test"
os.environ["OCR_ENGINE"] = "none"
os.environ["DOCLING_MODE"] = "never"
os.environ["OLLAMA_ENABLED"] = "false"
os.environ["COOKIE_SECURE"] = "false"
os.environ["DEFAULT_CURRENCY"] = "USD"

from fastapi.testclient import TestClient  # noqa: E402
from pymupdf import open as open_pdf  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    upload_dir = Path(os.environ["UPLOAD_DIR"])
    if upload_dir.exists():
        shutil.rmtree(upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def signup(client: TestClient, email: str = "owner@example.com", password: str = "correct-horse"):
    response = client.post(
        "/api/auth/setup",
        json={"email": email, "password": password, "name": "Owner"},
    )
    assert response.status_code == 201, response.text
    return response


@pytest.fixture
def auth_client(client: TestClient):
    signup(client)
    return client


def make_pdf(text: str) -> bytes:
    document = open_pdf()
    page = document.new_page()
    page.insert_textbox(
        (50, 50, 560, 780),
        text,
        fontsize=10,
        fontname="helv",
        lineheight=1.4,
    )
    data = document.tobytes()
    document.close()
    return data


SAMPLE_RECEIPT = """ACME COFFEE ROASTERS
123 Market Street, Springfield
Invoice No: INV-2026-0042
Date: 2026-05-14

Description Qty Unit Price Amount
Espresso Beans 2 12.50 25.00
Paper Filters 1 4.00 4.00

Subtotal 29.00
Sales Tax 2.32
Total $31.32
"""


def upload_receipt(client: TestClient, text: str = SAMPLE_RECEIPT, name: str = "receipt.pdf"):
    return client.post(
        "/api/documents",
        files={"file": (name, make_pdf(text), "application/pdf")},
    )
