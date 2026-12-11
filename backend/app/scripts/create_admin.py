"""Create an admin account (admins cannot self-register).

    python -m app.scripts.create_admin --email admin@yourdomain.in --name "Site Admin"

The password is prompted for, or read from the ADMIN_PASSWORD environment variable.
"""

import argparse
import getpass
import os
import sys

from pydantic import validate_email
from pydantic_core import PydanticCustomError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.db import models as _models  # noqa: F401
from app.db.session import SessionLocal
from app.modules.users import service as users_service
from app.modules.users.models import User, UserRole

MIN_ADMIN_PASSWORD = 12


def create_admin(db: Session, *, email: str, name: str, password: str, phone: str) -> User:
    """Validate like the public sign-up forms do, then create the admin."""
    try:
        _, email = validate_email(email)
    except PydanticCustomError as exc:
        raise ValueError(f"Invalid email: {exc}") from None
    if len(password) < MIN_ADMIN_PASSWORD:
        raise ValueError(f"Use at least {MIN_ADMIN_PASSWORD} characters for an admin password")
    user = users_service.create_user(
        db, name=name, email=email, phone=phone, password=password, role=UserRole.ADMIN
    )
    db.commit()
    return user


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a TutorNest admin account.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--phone", default="0000000000")
    args = parser.parse_args()

    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Admin password: ")
    with SessionLocal() as db:
        try:
            user = create_admin(
                db, email=args.email, name=args.name, password=password, phone=args.phone
            )
        except (ValueError, AppError) as exc:
            print(getattr(exc, "message", str(exc)), file=sys.stderr)
            return 1
    print(f"Admin {user.email} created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
