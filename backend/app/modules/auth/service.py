from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.exceptions import AuthError, PermissionDenied
from app.core.security import verify_password
from app.modules.auth.schemas import StudentRegister, TeacherRegister
from app.modules.teachers.models import TeacherProfile
from app.modules.users import service as users_service
from app.modules.users.models import User, UserRole


def register_student(db: Session, data: StudentRegister) -> User:
    user = users_service.create_user(
        db,
        name=data.name,
        email=data.email,
        phone=data.phone,
        password=data.password,
        role=UserRole.STUDENT,
    )
    user.parent_email = data.parent_email.lower() if data.parent_email else None
    user.parent_phone = data.parent_phone
    db.commit()
    return user


def register_teacher(db: Session, data: TeacherRegister) -> User:
    """The teacher can log in at once, but stays hidden from students until approved."""
    user = users_service.create_user(
        db,
        name=data.name,
        email=data.email,
        phone=data.phone,
        password=data.password,
        role=UserRole.TEACHER,
    )
    db.add(TeacherProfile(user=user))
    db.commit()
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = users_service.get_by_email(db, email)
    if not verify_password(password, user.password_hash if user else None) or user is None:
        raise AuthError("Incorrect email or password", code="invalid_credentials")
    if not user.is_active:
        raise PermissionDenied(
            "This account is blocked or suspended. Please contact support.", code="account_inactive"
        )
    user.last_login_at = utcnow()
    db.commit()
    return user
