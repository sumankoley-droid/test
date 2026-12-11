from pydantic import BaseModel, EmailStr, Field

from app.core.fields import Name, Password, Phone
from app.modules.users.schemas import UserRead


class TeacherRegister(BaseModel):
    """Step 1 of "Become a Tutor": the account. Teaching details follow on the profile page."""

    name: Name
    email: EmailStr
    phone: Phone
    password: Password


class StudentRegister(TeacherRegister):
    parent_email: EmailStr | None = None
    parent_phone: Phone | None = None


class LoginRequest(BaseModel):
    # Plain string: login only looks the address up, and a malformed one simply won't match.
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead
