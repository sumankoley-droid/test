"""Run the API and the background jobs in one process, for small hosts that give you only one.

    python -m app.scripts.serve_all

Creates the database if it is missing, applies the migrations, creates the first admin from
ADMIN_EMAIL and ADMIN_PASSWORD (such hosts often have no shell to run create_admin in), then
serves the API on 127.0.0.1:8000 with the scheduler in a background thread.

Run only one copy: a second one would run every job twice. Larger deployments should run
uvicorn and `python -m app.jobs` as separate services (see docker-compose.yml).
"""

import logging
import os
import threading
from pathlib import Path

import uvicorn
from alembic.config import Config
from sqlalchemy import create_engine, make_url, select, text
from sqlalchemy.exc import SQLAlchemyError

from alembic import command
from app.core.config import settings
from app.core.exceptions import AppError
from app.db.session import SessionLocal, connect_args
from app.jobs.__main__ import run_forever
from app.jobs.registry import load_jobs
from app.main import app
from app.modules.users.models import User, UserRole
from app.scripts.create_admin import create_admin

BACKEND_DIR = Path(__file__).resolve().parents[2]
logger = logging.getLogger("app.serve_all")


def prepare_database() -> None:
    url = make_url(settings.sqlalchemy_url)
    if url.get_backend_name() == "mysql":
        server = create_engine(
            url.set(database=""),  # "" connects without one; set() ignores None
            connect_args=connect_args(settings.sqlalchemy_url),
        )
        with server.connect() as conn:
            name = server.dialect.identifier_preparer.quote(url.database or "")
            conn.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS {name} "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
            if "TiDB" in str(conn.scalar(text("SELECT VERSION()"))):
                try:  # TiDB ignores CHECK constraints until this is on.
                    conn.execute(text("SET GLOBAL tidb_enable_check_constraint = ON"))
                except SQLAlchemyError as exc:
                    logger.warning("CHECK constraints stay off on this TiDB server: %s", exc)
        server.dispose()

    config = Config()  # no ini file: it would replace this process's logging setup
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(config, "head")


def ensure_admin() -> None:
    """Create the first admin. Does nothing once any admin exists."""
    email, password = os.environ.get("ADMIN_EMAIL"), os.environ.get("ADMIN_PASSWORD")
    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.role == UserRole.ADMIN).limit(1)):
            return
        if not email or not password:
            logger.warning("No admin account yet: set ADMIN_EMAIL and ADMIN_PASSWORD and restart")
            return
        name = os.environ.get("ADMIN_NAME") or "Site Admin"
        try:
            create_admin(db, email=email, name=name, password=password, phone="0000000000")
        except (ValueError, AppError) as exc:
            logger.error("Admin not created: %s", getattr(exc, "message", exc))
            return
    logger.info("Admin account created")


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    prepare_database()
    ensure_admin()
    jobs = list(load_jobs().values())
    threading.Thread(target=run_forever, args=(jobs,), name="scheduler", daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=8000, access_log=False)


if __name__ == "__main__":
    main()
