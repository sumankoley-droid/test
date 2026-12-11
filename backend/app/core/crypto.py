"""Symmetric encryption for secrets stored in the database (bank details, OAuth tokens)."""

import base64
import hashlib
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


@lru_cache
def _fernet() -> Fernet:
    key = settings.data_encryption_key
    if not key:
        # Development only (production requires DATA_ENCRYPTION_KEY, see config.py).
        key = base64.urlsafe_b64encode(
            hashlib.sha256(settings.jwt_secret.encode()).digest()
        ).decode()
    return Fernet(key.encode())


def encrypt_text(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt_text(token: str) -> str:
    """Raises ValueError if the token was not made with the current key."""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        raise ValueError("Could not decrypt a stored value; check DATA_ENCRYPTION_KEY") from None


def mask(value: str, visible: int = 4) -> str:
    """'123456789012' -> '********9012', for showing stored account numbers."""
    return "*" * max(len(value) - visible, 0) + value[-visible:]
