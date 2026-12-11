"""Login sets an httpOnly cookie (used by the web app) and also returns the token in the body
(for API clients and Swagger's Authorize button)."""

from fastapi import APIRouter, Response, status

from app.api.deps import DbSession
from app.core.config import settings
from app.core.security import create_access_token
from app.modules.auth import service
from app.modules.auth.schemas import AuthResponse, LoginRequest, StudentRegister, TeacherRegister
from app.modules.users.models import User
from app.modules.users.schemas import UserRead

router = APIRouter(prefix="/auth", tags=["auth"])

_COOKIE_OPTIONS = {"httponly": True, "samesite": "lax", "path": "/"}


def _start_session(response: Response, user: User) -> AuthResponse:
    token = create_access_token(user.id, user.role.value)
    response.set_cookie(
        settings.auth_cookie_name,
        token,
        max_age=settings.access_token_expire_minutes * 60,
        secure=settings.cookie_secure,
        **_COOKIE_OPTIONS,
    )
    return AuthResponse(access_token=token, user=UserRead.model_validate(user))


@router.post("/register/student", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register_student(body: StudentRegister, response: Response, db: DbSession) -> AuthResponse:
    return _start_session(response, service.register_student(db, body))


@router.post("/register/teacher", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register_teacher(body: TeacherRegister, response: Response, db: DbSession) -> AuthResponse:
    return _start_session(response, service.register_teacher(db, body))


@router.post("/login", response_model=AuthResponse)
def login(body: LoginRequest, response: Response, db: DbSession) -> AuthResponse:
    return _start_session(response, service.authenticate(db, body.email, body.password))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    response.delete_cookie(
        settings.auth_cookie_name, secure=settings.cookie_secure, **_COOKIE_OPTIONS
    )
