from fastapi import APIRouter, Request, status
from fastapi.responses import RedirectResponse

from app.api.deps import DbSession, TeacherUser
from app.core.config import settings
from app.core.security import decode_access_token
from app.modules.integrations import service
from app.modules.integrations.schemas import ConnectUrl, IntegrationStatus, ZoomSettings
from app.modules.users.models import User

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("/status", response_model=IntegrationStatus)
def integration_status(teacher: TeacherUser, db: DbSession) -> IntegrationStatus:
    return service.status(db, teacher)


@router.get("/google/connect", response_model=ConnectUrl)
def google_connect(teacher: TeacherUser, db: DbSession) -> ConnectUrl:
    """The Google consent page to send the teacher to."""
    return ConnectUrl(authorize_url=service.google_connect_url(db, teacher))


def _logged_in_user(request: Request, db: DbSession) -> User | None:
    """The browser's user, if any. The callback never fails with JSON: it redirects."""
    token = request.cookies.get(settings.auth_cookie_name)
    if not token:
        return None
    try:
        user = db.get(User, int(decode_access_token(token)["sub"]))
    except Exception:  # any bad token means "not logged in" here
        return None
    return user if user is not None and user.is_active else None


@router.get("/google/callback", include_in_schema=False)
def google_callback(
    request: Request,
    db: DbSession,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    """Google redirects here after consent; we store the grant and send the teacher back."""
    result = service.complete_google_connect(
        db, code=code, state=state, error=error, user=_logged_in_user(request, db)
    )
    page = f"{settings.public_app_url.rstrip('/')}/teacher/integrations"
    query = "google=connected" if result == "connected" else f"google=error&reason={result}"
    return RedirectResponse(f"{page}?{query}", status_code=status.HTTP_303_SEE_OTHER)


@router.delete("/google", status_code=status.HTTP_204_NO_CONTENT)
def google_disconnect(teacher: TeacherUser, db: DbSession) -> None:
    service.disconnect_google(db, teacher)


@router.put("/zoom", response_model=IntegrationStatus)
def zoom_settings(body: ZoomSettings, teacher: TeacherUser, db: DbSession) -> IntegrationStatus:
    service.set_zoom_email(db, teacher, body.user_email)
    return service.status(db, teacher)


# Every router of this module; app/api/router.py mounts them all.
routers = [router]
