"""Private file storage for uploads (teacher documents, answer files).

Files live outside any public folder and are only served through endpoints that check
permissions. Replace the two functions with S3/GCS calls later; callers keep the same API.
"""

import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import NotFound, RuleViolation

_EXTENSIONS = {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg"}
_MAGIC_BYTES = {".pdf": b"%PDF", ".png": b"\x89PNG\r\n\x1a\n", ".jpg": b"\xff\xd8\xff"}


def _root() -> Path:
    return Path(settings.upload_dir).resolve()


def save_private_file(upload: UploadFile, folder: str) -> str:
    """Validate and store an upload. Returns its path relative to the storage root."""
    ext = _EXTENSIONS.get(upload.content_type or "")
    if ext is None:
        raise RuleViolation("Only PDF, PNG or JPEG files are allowed")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = upload.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise RuleViolation(f"Files must be {settings.max_upload_mb} MB or smaller")
    if not data.startswith(_MAGIC_BYTES[ext]):
        raise RuleViolation("The file's content does not match its type")

    relative = Path(folder) / f"{uuid.uuid4().hex}{ext}"
    target = _root() / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return relative.as_posix()


def resolve_private_file(relative_path: str) -> Path:
    root = _root()
    path = (root / relative_path).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise NotFound("File not found")
    return path
