"""Private file storage for uploads (teacher documents, answer files).

Files live outside any public folder and are only served through endpoints that check
permissions. UPLOAD_STORE picks where they are kept:

- "disk" (default): under UPLOAD_DIR.
- "database": in the stored_file_chunks table, with UPLOAD_DIR as a cache. For hosts whose disk
  is wiped on every restart, such as free plans.

To use S3/GCS instead, replace the functions below; callers keep the same API.
"""

import os
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import delete, select

from app.core.config import settings
from app.core.exceptions import NotFound, RuleViolation
from app.db import session as db_session
from app.db.stored_file import CHUNK_BYTES, StoredFileChunk

_EXTENSIONS = {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg"}
_MAGIC_BYTES = {".pdf": b"%PDF", ".png": b"\x89PNG\r\n\x1a\n", ".jpg": b"\xff\xd8\xff"}


def _local_path(relative_path: str) -> Path:
    root = Path(settings.upload_dir).resolve()
    path = (root / relative_path).resolve()
    if not path.is_relative_to(root):
        raise NotFound("File not found")
    return path


def _write(target: Path, data: bytes) -> None:
    """Write to a temporary name first, so a reader never sees half a file."""
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f"{target.name}.{uuid.uuid4().hex}.part")
    partial.write_bytes(data)
    os.replace(partial, target)


def _in_database() -> bool:
    return settings.upload_store == "database"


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

    relative = (Path(folder) / f"{uuid.uuid4().hex}{ext}").as_posix()
    target = _local_path(relative)
    if _in_database():
        with db_session.SessionLocal.begin() as db:
            for seq, start in enumerate(range(0, len(data), CHUNK_BYTES)):
                chunk = data[start : start + CHUNK_BYTES]
                db.add(StoredFileChunk(path=relative, seq=seq, data=chunk))
    _write(target, data)
    return relative


def resolve_private_file(relative_path: str) -> Path:
    path = _local_path(relative_path)
    if not path.is_file() and _in_database():
        with db_session.SessionLocal() as db:
            chunks = db.scalars(
                select(StoredFileChunk.data)
                .where(StoredFileChunk.path == relative_path)
                .order_by(StoredFileChunk.seq)
            ).all()
        if chunks:
            _write(path, b"".join(chunks))
    if not path.is_file():
        raise NotFound("File not found")
    return path


def delete_private_file(relative_path: str) -> None:
    """Delete a stored file. Does nothing if it is already gone."""
    path = _local_path(relative_path)
    if _in_database():
        with db_session.SessionLocal.begin() as db:
            db.execute(delete(StoredFileChunk).where(StoredFileChunk.path == relative_path))
    path.unlink(missing_ok=True)
