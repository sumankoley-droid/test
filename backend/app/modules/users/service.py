from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict
from app.core.security import hash_password
from app.modules.users.models import User, UserRole
from app.modules.users.schemas import UserUpdate


def get_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.strip().lower()))


def create_user(
    db: Session, *, name: str, email: str, phone: str, password: str, role: UserRole
) -> User:
    """Add a user to the session without committing (callers own the transaction)."""
    if get_by_email(db, email):
        raise Conflict("An account with this email already exists", code="email_taken")
    user = User(
        name=name,
        email=email.strip().lower(),
        phone=phone,
        password_hash=hash_password(password),
        role=role,
    )
    db.add(user)
    db.flush()
    return user


def update_me(db: Session, user: User, data: UserUpdate) -> User:
    for field, value in data.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(user, field, value)
    db.commit()
    return user
