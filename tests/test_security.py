import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "api"))

from unittest.mock import patch
import pytest


@pytest.fixture(autouse=True)
def mock_settings():
    with patch("core.security.get_settings") as mock:
        mock.return_value.jwt_secret_key = "test_secret_key_for_unit_tests_only"
        mock.return_value.jwt_algorithm = "HS256"
        mock.return_value.access_token_expire_minutes = 30
        mock.return_value.refresh_token_expire_days = 7
        yield mock


def test_password_hash_and_verify_roundtrip():
    from core.security import hash_password, verify_password
    hashed = hash_password("correct_password123")
    assert verify_password("correct_password123", hashed) is True
    assert verify_password("wrong_password", hashed) is False


def test_hash_is_not_plaintext():
    from core.security import hash_password
    hashed = hash_password("my_password")
    assert hashed != "my_password"
    assert hashed.startswith("$2b$")  # bcrypt hash prefix


def test_access_token_roundtrip():
    from core.security import create_access_token, decode_token
    import importlib, core.security
    importlib.reload(core.security)  # pick up mocked settings
    from core.security import create_access_token, decode_token

    token = create_access_token("user-123")
    payload = decode_token(token)
    assert payload is not None
    assert payload["sub"] == "user-123"
    assert payload["type"] == "access"


def test_refresh_token_has_correct_type():
    import importlib, core.security
    importlib.reload(core.security)
    from core.security import create_refresh_token, decode_token

    token = create_refresh_token("user-456")
    payload = decode_token(token)
    assert payload["type"] == "refresh"


def test_invalid_token_returns_none():
    import importlib, core.security
    importlib.reload(core.security)
    from core.security import decode_token

    assert decode_token("not.a.valid.jwt") is None
