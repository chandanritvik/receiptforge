from __future__ import annotations

import importlib.util
import logging
import threading
from pathlib import Path

log = logging.getLogger(__name__)

_docling_lock = threading.Lock()
_docling_converter = None
_docling_failed = False


def docling_available() -> bool:
    return importlib.util.find_spec("docling") is not None


def _get_converter():
    global _docling_converter, _docling_failed
    if _docling_converter is not None or _docling_failed:
        return _docling_converter
    with _docling_lock:
        if _docling_converter is not None or _docling_failed:
            return _docling_converter
        try:
            from docling.document_converter import DocumentConverter  # type: ignore

            _docling_converter = DocumentConverter()
        except Exception as exc:  # pragma: no cover - optional heavy dependency
            log.warning("Docling could not be initialised: %s", exc)
            _docling_failed = True
    return _docling_converter


def extract_with_docling(path: Path) -> str | None:
    """Return Markdown with layout/tables when Docling is installed."""
    converter = _get_converter()
    if converter is None:
        return None
    try:
        result = converter.convert(str(path))
        document = getattr(result, "document", None)
        if document is None:
            return None
        markdown = document.export_to_markdown()
        return markdown if markdown and markdown.strip() else None
    except Exception as exc:  # pragma: no cover - optional heavy dependency
        log.warning("Docling extraction failed: %s", exc)
        return None
