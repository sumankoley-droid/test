"""Engine, session factory and the FastAPI session dependency."""

import ssl
from collections.abc import Iterator
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

# MySQL 8's default SQL mode. Set per connection so MariaDB (e.g. XAMPP, which ships in
# non-strict mode) also rejects bad data instead of silently truncating it.
STRICT_SQL_MODE = (
    "ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,"
    "ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION"
)


def connect_args(url: str) -> dict[str, Any]:
    """Driver options every MySQL connection needs, including the migrations in alembic/env.py."""
    if url.startswith(("mysql", "mariadb")) and settings.mysql_ssl:
        return {"ssl": ssl.create_default_context()}
    return {}


def _engine_options(url: str) -> dict[str, Any]:
    if url.startswith(("mysql", "mariadb")):
        return {
            "pool_pre_ping": True,
            "pool_recycle": 300,  # cloud databases drop idle connections after about 5 minutes
            "pool_size": 10,
            "max_overflow": 20,
            # UTC timestamps (matching the app) and strict mode on every connection.
            "connect_args": {
                **connect_args(url),
                "init_command": f"SET time_zone = '+00:00', sql_mode = '{STRICT_SQL_MODE}'",
            },
        }
    if url.startswith("sqlite"):
        return {"connect_args": {"check_same_thread": False}}
    return {}


engine = create_engine(
    settings.sqlalchemy_url, echo=settings.db_echo, **_engine_options(settings.sqlalchemy_url)
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """One session per request. Services commit; anything uncommitted is rolled back."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
