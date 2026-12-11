from fastapi.testclient import TestClient

from app.core.config import settings
from tests.factories import API, PASSWORD, auth, register_student


def test_register_sets_cookie_and_me_works(client: TestClient) -> None:
    register_student(client, email="Asha@Example.com")

    assert client.cookies.get(settings.auth_cookie_name)
    me = client.get(f"{API}/users/me")  # authenticated by the cookie alone
    assert me.status_code == 200
    assert me.json()["email"] == "asha@example.com"
    assert me.json()["phone"] == "9876543210"
    assert me.json()["created_at"].endswith("Z")


def test_duplicate_email_is_rejected(client: TestClient) -> None:
    register_student(client)
    response = client.post(
        f"{API}/auth/register/student",
        json={
            "name": "Other",
            "email": "student@example.com",
            "phone": "9876543211",
            "password": PASSWORD,
        },
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"


def test_wrong_password_and_unknown_email_look_the_same(client: TestClient) -> None:
    register_student(client)
    wrong = client.post(
        f"{API}/auth/login", json={"email": "student@example.com", "password": "nope"}
    )
    unknown = client.post(
        f"{API}/auth/login", json={"email": "who@example.com", "password": "nope"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_logout_clears_the_session(client: TestClient) -> None:
    register_student(client)
    assert client.post(f"{API}/auth/logout").status_code == 204
    assert client.get(f"{API}/users/me").status_code == 401


def test_role_pages_are_checked_on_the_server(client: TestClient) -> None:
    token = register_student(client)
    client.cookies.clear()
    assert client.get(f"{API}/admin/dashboard").status_code == 401
    assert client.get(f"{API}/admin/dashboard", headers=auth(token)).status_code == 403
    assert client.get(f"{API}/teachers/me/profile", headers=auth(token)).status_code == 403


def test_invalid_phone_is_rejected(client: TestClient) -> None:
    response = client.post(
        f"{API}/auth/register/student",
        json={"name": "Asha", "email": "a@example.com", "phone": "12", "password": PASSWORD},
    )
    assert response.status_code == 422
