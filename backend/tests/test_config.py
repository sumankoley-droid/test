import base64

import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError

from app.core.config import Settings

RAW = b"\xfb\xff\xbf" * 10 + b"\x01\x02"  # 32 bytes whose base64 is full of + and /


@pytest.mark.parametrize(
    "key",
    [
        base64.urlsafe_b64encode(RAW).decode(),
        base64.b64encode(RAW).decode(),  # what Render generates
        base64.b64encode(RAW).decode().rstrip("="),
    ],
)
def test_encryption_key_accepts_either_base64_alphabet(key):
    expected = base64.urlsafe_b64encode(RAW).decode()
    assert Settings(_env_file=None, data_encryption_key=key).data_encryption_key == expected
    Fernet(expected)


@pytest.mark.parametrize("key", ["too-short", "not base64 at all!", "A" * 64])
def test_bad_encryption_key_stops_the_app_at_startup(key):
    with pytest.raises(ValidationError, match="DATA_ENCRYPTION_KEY"):
        Settings(_env_file=None, data_encryption_key=key)
