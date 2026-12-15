"""Uploaded files kept in the database, for hosts without a persistent disk.

Used only when UPLOAD_STORE=database (see app.core.storage). A file is split into chunks so
no single row gets near the row-size limit of MySQL-compatible servers (6 MB on TiDB).
"""

from datetime import datetime

from sqlalchemy import DateTime, Integer, LargeBinary, String
from sqlalchemy.dialects.mysql import MEDIUMBLOB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.clock import utcnow
from app.db.base import Base

CHUNK_BYTES = 1024 * 1024


class StoredFileChunk(Base):
    __tablename__ = "stored_file_chunks"

    path: Mapped[str] = mapped_column(String(255), primary_key=True)
    seq: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    data: Mapped[bytes] = mapped_column(LargeBinary().with_variant(MEDIUMBLOB(), "mysql"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
