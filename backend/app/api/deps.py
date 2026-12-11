"""Request dependencies: database session, current user and role guards.

Every role check happens here, on the server, for every request (spec Section 2).
"""

from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AuthError, PermissionDenied
from app.core.security import decode_access_token
from app.db.session import get_db
from app.modules.users.models import User, UserRole

DbSession = Annotated[Session, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    """Accepts `Authorization: Bearer <token>` (API clients, Swagger) or the httpOnly cookie
    the web app uses."""
    token = (
        credentials.credentials if credentials else request.cookies.get(settings.auth_cookie_name)
    )
    if not token:
        raise AuthError("Please log in")
    try:
        claims = decode_access_token(token)
        user_id = int(claims["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise AuthError(
            "Your session has expired. Please log in again", code="invalid_token"
        ) from None

    user = db.get(User, user_id)
    if user is None:
        raise AuthError("Please log in", code="invalid_token")
    if not user.is_active:
        raise PermissionDenied("This account is blocked or suspended", code="account_inactive")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: UserRole) -> Callable[[User], User]:
    def _check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise PermissionDenied("You do not have access to this page")
        return user

    return _check


StudentUser = Annotated[User, Depends(require_roles(UserRole.STUDENT))]
TeacherUser = Annotated[User, Depends(require_roles(UserRole.TEACHER))]
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]
StudentOrTeacher = Annotated[User, Depends(require_roles(UserRole.STUDENT, UserRole.TEACHER))]
