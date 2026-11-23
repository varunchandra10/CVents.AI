"""
security.py — CVents.AI
Session Authentication & Cryptographic Security Utilities.

Manages IPC authentication tokens between Tauri desktop shell and FastAPI backend.
"""

import hmac
import secrets
from typing import Optional

from backend.core.exceptions import AuthenticationError


def generate_session_token() -> str:
    """
    Generates a cryptographically secure, URL-safe session token (256 bits of entropy).
    Passed from Tauri parent supervisor to FastAPI backend via environment or header.
    """
    return secrets.token_urlsafe(32)


def verify_session_token(provided_token: Optional[str], expected_token: Optional[str]) -> bool:
    """
    Constant-time token verification to prevent timing attacks.
    """
    if not provided_token or not expected_token:
        return False
    return hmac.compare_digest(provided_token, expected_token)


def authenticate_request(provided_token: Optional[str], expected_token: Optional[str]) -> None:
    """
    Raises AuthenticationError if the provided token does not match the expected session token.
    """
    if not verify_session_token(provided_token, expected_token):
        raise AuthenticationError("Session authentication token is invalid or missing.")
