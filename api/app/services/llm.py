from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from ..config import Settings

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You extract accounting data from OCR text of receipts and invoices.
Return one JSON object and nothing else. Do not invent data: use null when a value
is absent or uncertain. Dates must be YYYY-MM-DD. Amounts must be plain numbers
without currency symbols. The currency must be a three-letter ISO 4217 code.
Line item amounts are the extended line totals, not the unit price.
Only include line items that are explicitly present in the text.

JSON shape:
{
  "vendor": string|null,
  "date": "YYYY-MM-DD"|null,
  "currency": string|null,
  "subtotal": number|null,
  "tax": number|null,
  "total": number|null,
  "invoice_number": string|null,
  "category": string|null,
  "line_items": [
    {"description": string, "quantity": number|null, "unit_price": number|null, "amount": number|null}
  ]
}"""


def ollama_available(settings: Settings, timeout: float = 1.5) -> bool:
    try:
        response = httpx.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags", timeout=timeout)
        return response.status_code == 200
    except httpx.HTTPError:
        return False


def extract_with_ollama(text: str, settings: Settings) -> dict[str, Any] | None:
    if not settings.ollama_enabled or not text.strip():
        return None
    payload = {
        "model": settings.ollama_model,
        "stream": False,
        "format": "json",
        "keep_alive": "5m",
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": "Extract the fields from this receipt text:\n\n" + text[:16000],
            },
        ],
        "options": {"temperature": 0},
    }
    try:
        response = httpx.post(
            f"{settings.ollama_base_url.rstrip('/')}/api/chat",
            json=payload,
            timeout=settings.ollama_timeout_seconds,
        )
        response.raise_for_status()
        body = response.json()
        content = body.get("message", {}).get("content", "")
        content = re.sub(r"^\s*```(?:json)?\s*", "", content)
        content = re.sub(r"\s*```\s*$", "", content)
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            return None
        return parsed
    except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
        log.warning("Ollama extraction failed: %s", exc)
        return None
