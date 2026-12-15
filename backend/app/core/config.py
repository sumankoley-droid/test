"""Application settings, read from environment variables or backend/.env."""

import base64
import binascii
from functools import lru_cache
from typing import Literal
from urllib.parse import quote_plus

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "dev-only-insecure-secret-change-me-0000"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "TutorNest API"
    platform_name: str = "TutorNest"  # shown on certificates, receipts and emails
    environment: str = "development"  # development | test | production
    api_prefix: str = "/api/v1"
    app_timezone: str = "Asia/Kolkata"
    # Where users open the web app. Used in emails, QR codes and OAuth redirects.
    public_app_url: str = "http://localhost:3000"

    # Database: set DATABASE_URL directly, or the MYSQL_* parts.
    database_url: str | None = None
    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_user: str = "tutornest"
    mysql_password: str = "tutornest"
    mysql_database: str = "tutornest"
    # Connect over TLS and check the server's certificate. Cloud databases usually require it.
    mysql_ssl: bool = False
    db_echo: bool = False

    # Auth
    jwt_secret: str = DEV_JWT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24
    auth_cookie_name: str = "tn_access_token"
    cookie_secure: bool = False

    # Encrypts stored secrets (bank details, OAuth tokens). A Fernet key:
    # python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    # Development falls back to a key derived from JWT_SECRET.
    data_encryption_key: str | None = None

    # Only needed when a browser calls the API cross-origin. The Next.js app proxies /api,
    # so in the default setup every request is same-origin.
    cors_origins: list[str] = ["http://localhost:3000"]

    # Private uploads (teacher documents, answer files). Never served as static files.
    upload_dir: str = "storage/private"
    # "database" also keeps uploads in the database, for hosts that wipe their disk on restart.
    upload_store: Literal["disk", "database"] = "disk"
    max_upload_mb: int = 5

    # Email (any SMTP service). Email is off until SMTP_HOST is set.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "TutorNest <no-reply@tutornest.in>"
    smtp_starttls: bool = True
    smtp_ssl: bool = False

    # SMS. "console" only logs messages (development). Indian SMS also needs DLT templates.
    sms_provider: Literal["none", "console", "twilio"] = "none"
    twilio_account_sid: str | None = None
    twilio_auth_token: str | None = None
    twilio_from_number: str | None = None

    # Payments. "fake" confirms payments without money moving: development and tests only.
    payment_gateway: Literal["none", "fake", "razorpay"] = "fake"
    razorpay_key_id: str | None = None
    razorpay_key_secret: str | None = None
    razorpay_webhook_secret: str | None = None

    # Automatic meeting links and attendance reports (Section 14.3, 17.2).
    # Zoom: a Server-to-Server OAuth app on the platform's Zoom account.
    zoom_account_id: str | None = None
    zoom_client_id: str | None = None
    zoom_client_secret: str | None = None
    # Google Meet: an OAuth client; each teacher connects their own Google account.
    google_client_id: str | None = None
    google_client_secret: str | None = None

    # Background jobs (python -m app.jobs): how often the scheduler wakes up.
    scheduler_interval_seconds: int = 60

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        return (
            f"mysql+pymysql://{quote_plus(self.mysql_user)}:{quote_plus(self.mysql_password)}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}?charset=utf8mb4"
        )

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def email_enabled(self) -> bool:
        return bool(self.smtp_host)

    @property
    def sms_enabled(self) -> bool:
        return self.sms_provider != "none"

    @field_validator("data_encryption_key")
    @classmethod
    def _check_encryption_key(cls, value: str | None) -> str | None:
        """Accept standard base64 too: hosts that generate secrets (Render) use + and /."""
        if not value:
            return None
        key = value.strip().replace("+", "-").replace("/", "_").rstrip("=")
        key += "=" * (-len(key) % 4)
        try:
            valid = len(base64.b64decode(key, altchars=b"-_", validate=True)) == 32
        except binascii.Error:
            valid = False
        if not valid:
            raise ValueError("DATA_ENCRYPTION_KEY must be 32 random bytes in base64 (a Fernet key)")
        return key

    @model_validator(mode="after")
    def _check_production_settings(self) -> "Settings":
        if self.is_production:
            if self.jwt_secret == DEV_JWT_SECRET or len(self.jwt_secret) < 32:
                raise ValueError("Set JWT_SECRET to a random value of 32+ characters in production")
            if not self.cookie_secure:
                raise ValueError("Set COOKIE_SECURE=true in production (HTTPS only)")
            if not self.data_encryption_key:
                raise ValueError("Set DATA_ENCRYPTION_KEY (a Fernet key) in production")
            if self.payment_gateway == "fake":
                raise ValueError("PAYMENT_GATEWAY=fake is for development only")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
