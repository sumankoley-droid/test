"""Tests run against an in-memory SQLite database, so they need no MySQL server."""

import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["ENVIRONMENT"] = "test"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-0123456789"

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.models import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.modules.users.models import User, UserRole  # noqa: E402
from tests.factories import (  # noqa: E402
    PASSWORD,
    auth,
    complete_teacher_profile,
    register_teacher,
)


@pytest.fixture
def engine() -> Iterator[Engine]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    with session_factory() as session:
        yield session


@pytest.fixture
def client(session_factory, tmp_path, monkeypatch) -> Iterator[TestClient]:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    app = create_app()

    def _get_test_db() -> Iterator[Session]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _get_test_db
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def admin_token(client: TestClient, db: Session) -> str:
    db.add(
        User(
            name="Site Admin",
            email="admin@example.com",
            phone="9000000000",
            password_hash=hash_password(PASSWORD),
            role=UserRole.ADMIN,
        )
    )
    db.commit()
    response = client.post(
        "/api/v1/auth/login", json={"email": "admin@example.com", "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest.fixture
def approved_teacher(client: TestClient, admin_token: str) -> dict:
    token = register_teacher(client)
    profile = complete_teacher_profile(client, token)
    response = client.post(
        f"/api/v1/admin/teachers/{profile['id']}/approve", headers=auth(admin_token)
    )
    assert response.status_code == 200, response.text
    return {"token": token, "id": profile["id"]}
