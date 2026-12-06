from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from ..config import Settings
from .docling import docling_available, extract_with_docling
from .ocr import available_engines, ocr_image_bytes

log = logging.getLogger(__name__)

IMAGE_SUFFIXES = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/tiff": "tiff",
    "image/webp": "webp",
}


class ExtractionError(Exception):
    pass


@dataclass
class ExtractionResult:
    text: str
    meta: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def _normalize_docling_markdown(markdown: str) -> str:
    lines: list[str] = []
    for line in markdown.splitlines():
        if re.fullmatch(r"\s*\|?[\s:|\-]+\|?\s*", line):
            continue
        line = line.replace("|", " ")
        line = re.sub(r"^#{1,6}\s*", "", line)
        line = re.sub(r"^\s*[-*+]\s+", "", line)
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def extract_document(path: Path, mime_type: str, settings: Settings) -> ExtractionResult:
    started = time.perf_counter()
    warnings: list[str] = []
    text = ""
    meta: dict = {
        "pages": 1,
        "text_source": "none",
        "ocr_engine": "none",
        "docling_used": False,
        "native_chars": 0,
        "warnings": warnings,
    }

    if mime_type == "application/pdf":
        try:
            pdf = pymupdf.open(path)
        except Exception as exc:
            raise ExtractionError(f"Could not open PDF: {exc}") from exc

        try:
            page_count = pdf.page_count
            meta["pages"] = page_count
            native_parts: list[str] = []
            for page in pdf:
                native_parts.append(page.get_text("text") or "")
            native_text = "\n\n".join(native_parts).strip()
            meta["native_chars"] = len(native_text)

            docling_text = None
            should_try_docling = (
                settings.docling_mode == "always"
                or (
                    settings.docling_mode == "auto"
                    and docling_available()
                    and len(native_text) < 200
                )
            )
            if should_try_docling:
                if docling_available():
                    raw = extract_with_docling(path)
                    if raw:
                        docling_text = _normalize_docling_markdown(raw)
                        meta["docling_used"] = True
                    else:
                        warnings.append("Docling was enabled but returned no text.")
                elif settings.docling_mode == "always":
                    warnings.append("Docling is not installed; using native extraction.")

            engines = available_engines(settings)
            ocr_text = ""
            ocr_engine = "none"
            if len(native_text) < 40:
                if not engines:
                    warnings.append(
                        "No OCR engine is available. Install Tesseract or PaddleOCR "
                        "to read scanned documents."
                    )
                else:
                    ocr_parts: list[str] = []
                    pages_to_ocr = min(page_count, settings.max_ocr_pages)
                    if page_count > pages_to_ocr:
                        warnings.append(
                            f"Only the first {pages_to_ocr} pages were OCR processed."
                        )
                    for page in pdf:
                        if page.number >= pages_to_ocr:
                            break
                        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2.5, 2.5), alpha=False)
                        text, engine = ocr_image_bytes(
                            pixmap.tobytes("png"), "png", settings
                        )
                        if text:
                            ocr_parts.append(text)
                            if ocr_engine == "none":
                                ocr_engine = engine
                    ocr_text = "\n\n".join(ocr_parts).strip()
                    meta["ocr_engine"] = ocr_engine

            if docling_text and len(docling_text) >= 30:
                text = docling_text
                if native_text and len(native_text) > len(docling_text) * 1.5:
                    text = native_text + "\n\n" + docling_text
                meta["text_source"] = "docling"
            elif native_text:
                text = native_text
                meta["text_source"] = "pdf-text"
                if ocr_text:
                    text = native_text + "\n\n" + ocr_text
                    meta["text_source"] = "pdf-text+ocr"
            else:
                text = ocr_text
                meta["text_source"] = "ocr" if ocr_text else "none"
        finally:
            pdf.close()
    else:
        suffix = IMAGE_SUFFIXES.get(mime_type)
        if suffix is None:
            raise ExtractionError(f"Unsupported document type: {mime_type}")
        if not available_engines(settings):
            warnings.append(
                "No OCR engine is available. Install Tesseract or PaddleOCR "
                "to read image uploads."
            )
            meta["text_source"] = "none"
        else:
            text, engine = ocr_image_bytes(path.read_bytes(), suffix, settings)
            meta["ocr_engine"] = engine
            meta["text_source"] = "ocr" if text else "none"
            if not text:
                warnings.append("OCR completed but produced no text.")

    if not text.strip():
        warnings.append("No machine-readable text was found in this document.")

    meta["text_chars"] = len(text)
    meta["duration_ms"] = int((time.perf_counter() - started) * 1000)
    meta["warnings"] = warnings
    return ExtractionResult(text=text, meta=meta, warnings=warnings)
