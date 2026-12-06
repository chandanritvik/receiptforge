from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from ..config import Settings

SAFE_STORED_NAME = re.compile(r"^[a-f0-9]{32}\.(pdf|png|jpg|tiff|webp)$")

PDF_MAGIC = b"%PDF"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"
TIFF_MAGICS = (b"II*\x00", b"MM\x00*")


class UploadRejected(Exception):
    def __init__(self, message: str, status_code: int = 415) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


@dataclass
class StoredFile:
    stored_name: str
    original_filename: str
    mime_type: str
    size_bytes: int


def sanitize_filename(name: str) -> str:
    name = (name or "document").replace("\\", "/").split("/")[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip().strip(".")
    name = re.sub(r"\s+", " ", name)
    if not name:
        name = "document"
    if len(name) > 180:
        stem, dot, suffix = name.rpartition(".")
        name = (stem[:170] + dot + suffix[:9]) if dot else name[:180]
    return name


def detect_type(header: bytes) -> tuple[str, str] | None:
    if header.lstrip().startswith(PDF_MAGIC):
        return "pdf", "application/pdf"
    if header.startswith(PNG_MAGIC):
        return "png", "image/png"
    if header.startswith(JPEG_MAGIC):
        return "jpg", "image/jpeg"
    if header.startswith(TIFF_MAGICS):
        return "tiff", "image/tiff"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "webp", "image/webp"
    return None


def save_upload(upload: UploadFile, settings: Settings) -> StoredFile:
    original = sanitize_filename(upload.filename or "document")
    header = upload.file.read(32)
    detected = detect_type(header)
    if detected is None:
        raise UploadRejected(
            "Unsupported file type. Upload a PDF, PNG, JPEG, TIFF or WebP file."
        )
    suffix, mime_type = detected
    upload.file.seek(0)

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{secrets.token_hex(16)}.{suffix}"
    target = settings.upload_dir / stored_name
    temp_target = target.with_suffix(target.suffix + ".part")
    total = 0
    try:
        with temp_target.open("wb") as out:
            while True:
                chunk = upload.file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > settings.max_upload_bytes:
                    raise UploadRejected(
                        f"File exceeds the {settings.max_upload_mb} MB upload limit.",
                        status_code=413,
                    )
                out.write(chunk)
        temp_target.replace(target)
    except Exception:
        temp_target.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        raise

    if total == 0:
        target.unlink(missing_ok=True)
        raise UploadRejected("The uploaded file is empty.", status_code=400)

    return StoredFile(
        stored_name=stored_name,
        original_filename=original,
        mime_type=mime_type,
        size_bytes=total,
    )


def path_for(stored_name: str, settings: Settings) -> Path:
    """Resolve a server-generated filename and refuse anything else."""
    if not SAFE_STORED_NAME.fullmatch(stored_name):
        raise FileNotFoundError("Invalid stored filename")
    path = (settings.upload_dir / stored_name).resolve()
    root = settings.upload_dir.resolve()
    if root not in path.parents:
        raise FileNotFoundError("Invalid stored filename")
    return path


def delete_file(stored_name: str, settings: Settings) -> None:
    try:
        path_for(stored_name, settings).unlink(missing_ok=True)
    except FileNotFoundError:
        return


def disk_usage(settings: Settings) -> int:
    if not settings.upload_dir.exists():
        return 0
    total = 0
    for path in settings.upload_dir.glob("*"):
        if path.is_file():
            try:
                total += path.stat().st_size
            except OSError:
                pass
    return total
