"""
test_security.py — CVents.AI
Unit tests for session token generation, constant-time verification, and IPC auth.
"""

import pytest

from backend.core.exceptions import AuthenticationError
from backend.core.security import (
    authenticate_request,
    generate_session_token,
    verify_session_token,
)


def test_session_token_generation() -> None:
    token1 = generate_session_token()
    token2 = generate_session_token()

    assert len(token1) >= 40
    assert token1 != token2


def test_verify_session_token() -> None:
    token = generate_session_token()
    assert verify_session_token(token, token) is True
    assert verify_session_token(token, "wrong_token") is False
    assert verify_session_token(None, token) is False
    assert verify_session_token(token, None) is False


def test_authenticate_request_raises() -> None:
    token = generate_session_token()
    # Correct token does not raise
    authenticate_request(token, token)

    # Invalid token raises AuthenticationError with 401 status code
    with pytest.raises(AuthenticationError) as exc_info:
        authenticate_request("invalid_token", token)
    assert exc_info.value.status_code == 401
