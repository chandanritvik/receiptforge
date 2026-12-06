from __future__ import annotations

import importlib.util
import logging
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from ..config import Settings

log = logging.getLogger(__name__)

_paddle_lock = threading.Lock()
_paddle_engine = None
_paddle_failed = False


def tesseract_available() -> bool:
    return shutil.which("tesseract") is not None


def paddle_available() -> bool:
    return importlib.util.find_spec("paddleocr") is not None


def _run_tesseract(path: Path) -> str:
    try:
        completed = subprocess.run(
            [
                "tesseract",
                str(path),
                "stdout",
                "-l",
                "eng",
                "--psm",
                "6",
            ],
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        log.warning("Tesseract failed: %s", exc)
        return ""
    if completed.returncode != 0:
        log.warning("Tesseract exited with %s: %s", completed.returncode, completed.stderr[:300])
        return ""
    return completed.stdout or ""


def _get_paddle_engine():
    global _paddle_engine, _paddle_failed
    if _paddle_engine is not None or _paddle_failed:
        return _paddle_engine
    with _paddle_lock:
        if _paddle_engine is not None or _paddle_failed:
            return _paddle_engine
        try:
            from paddleocr import PaddleOCR  # type: ignore

            try:
                # PaddleOCR 3.x API
                _paddle_engine = PaddleOCR(
                    use_doc_orientation_classify=False,
                    use_doc_unwarping=False,
                    use_textline_orientation=True,
                    lang="en",
                )
            except TypeError:
                # PaddleOCR 2.x API
                _paddle_engine = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
        except Exception as exc:  # pragma: no cover - optional heavy dependency
            log.warning("PaddleOCR could not be initialised: %s", exc)
            _paddle_failed = True
    return _paddle_engine


def _collect_paddle_texts(node, out: list[str]) -> None:
    """Walk the several result shapes emitted by PaddleOCR 2.x and 3.x."""
    if node is None:
        return
    if isinstance(node, dict):
        texts = node.get("rec_texts")
        if isinstance(texts, list):
            out.extend(str(item) for item in texts if item)
            return
        for value in node.values():
            _collect_paddle_texts(value, out)
        return
    if isinstance(node, (list, tuple)):
        if (
            len(node) == 2
            and isinstance(node[0], (list, tuple))
            and isinstance(node[1], (list, tuple))
            and len(node[1]) >= 1
            and isinstance(node[1][0], str)
        ):
            out.append(node[1][0])
            return
        for item in node:
            _collect_paddle_texts(item, out)


def _run_paddle(path: Path) -> str:
    engine = _get_paddle_engine()
    if engine is None:
        return ""
    try:
        if hasattr(engine, "predict"):
            result = engine.predict(str(path))
        else:  # pragma: no cover - older PaddleOCR
            result = engine.ocr(str(path), cls=True)
        pieces: list[str] = []
        _collect_paddle_texts(result, pieces)
        return "\n".join(pieces)
    except Exception as exc:  # pragma: no cover - optional heavy dependency
        log.warning("PaddleOCR failed: %s", exc)
        return ""


def available_engines(settings: Settings) -> list[str]:
    if settings.ocr_engine == "none":
        return []
    if settings.ocr_engine == "paddle":
        return ["paddle"] if paddle_available() else []
    if settings.ocr_engine == "tesseract":
        return ["tesseract"] if tesseract_available() else []
    engines: list[str] = []
    if paddle_available():
        engines.append("paddle")
    if tesseract_available():
        engines.append("tesseract")
    return engines


def ocr_image_bytes(data: bytes, suffix: str, settings: Settings) -> tuple[str, str]:
    """OCR an image, returning (text, engine). Empty text means no engine worked."""
    engines = available_engines(settings)
    if not engines:
        return "", "none"
    suffix = "." + suffix.lstrip(".")
    handle = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    path = Path(handle.name)
    try:
        handle.write(data)
        handle.close()
        for engine in engines:
            text = _run_paddle(path) if engine == "paddle" else _run_tesseract(path)
            if text.strip():
                return text, engine
        return "", engines[0]
    finally:
        path.unlink(missing_ok=True)
