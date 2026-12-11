import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.scripts.create_admin import create_admin
from tests.factories import API


def test_admin_email_is_validated_like_sign_up(db: Session) -> None:
    # A reserved domain would be refused at sign-up, so it must not reach the database here.
    with pytest.raises(ValueError):
        create_admin(
            db,
            email="admin@tutornest.test",
            name="Admin",
            password="long-enough-pass",
            phone="9000000000",
        )
    with pytest.raises(ValueError):
        create_admin(
            db, email="admin@example.com", name="Admin", password="short", phone="9000000000"
        )


def test_created_admin_can_log_in(client: TestClient, db: Session) -> None:
    create_admin(
        db,
        email="Admin@TutorNest.in",
        name="Admin",
        password="long-enough-pass",
        phone="9000000000",
    )
    response = client.post(
        f"{API}/auth/login", json={"email": "admin@tutornest.in", "password": "long-enough-pass"}
    )
    assert response.status_code == 200
    assert response.json()["user"]["role"] == "admin"
