"""Uploads kept in the database survive a wiped disk (UPLOAD_STORE=database)."""

import io
import shutil
from pathlib import Path

import pytest
from fastapi import UploadFile
from sqlalchemy import func, select
from starlette.datastructures import Headers

from app.core import storage
from app.core.config import settings
from app.core.exceptions import NotFound
from app.db import session as db_session
from app.db.stored_file import CHUNK_BYTES, StoredFileChunk

PDF = b"%PDF-1.7\n" + bytes(range(256)) * 10_000  # about 2.5 MB: three chunks


def _upload() -> UploadFile:
    headers = Headers({"content-type": "application/pdf"})
    return UploadFile(io.BytesIO(PDF), filename="degree.pdf", headers=headers)


@pytest.fixture
def uploads(tmp_path, monkeypatch, session_factory) -> Path:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    monkeypatch.setattr(db_session, "SessionLocal", session_factory)
    return tmp_path / "uploads"


def _chunks(db) -> int:
    return db.scalar(select(func.count()).select_from(StoredFileChunk))


def test_database_store_survives_a_wiped_disk(uploads, db, monkeypatch):
    monkeypatch.setattr(settings, "upload_store", "database")
    relative = storage.save_private_file(_upload(), "teacher-documents/1")
    assert _chunks(db) == len(PDF) // CHUNK_BYTES + 1

    shutil.rmtree(uploads)
    assert storage.resolve_private_file(relative).read_bytes() == PDF
    assert not list(uploads.rglob("*.part"))


def test_deleted_file_does_not_come_back(uploads, db, monkeypatch):
    monkeypatch.setattr(settings, "upload_store", "database")
    relative = storage.save_private_file(_upload(), "class-materials/1")
    storage.delete_private_file(relative)
    storage.delete_private_file(relative)  # already gone: no error
    assert _chunks(db) == 0
    with pytest.raises(NotFound):
        storage.resolve_private_file(relative)


def test_disk_store_keeps_nothing_in_the_database(uploads, db):
    relative = storage.save_private_file(_upload(), "class-materials/1")
    assert storage.resolve_private_file(relative).read_bytes() == PDF
    assert _chunks(db) == 0


@pytest.mark.parametrize("store", ["disk", "database"])
def test_paths_outside_the_upload_folder_are_refused(uploads, monkeypatch, store):
    monkeypatch.setattr(settings, "upload_store", store)
    for action in (storage.resolve_private_file, storage.delete_private_file):
        with pytest.raises(NotFound):
            action("../../secret.pdf")
