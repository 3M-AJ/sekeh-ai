"""Short-lived JWT tokens that bridge OTP verification and account creation."""
from __future__ import annotations

from datetime import timedelta

from flask import current_app
from flask_jwt_extended import create_access_token, decode_token

from chat_api.utils.response_utils import normalize_email

SIGNUP_PURPOSE = "signup"


def _signup_token_minutes() -> int:
    try:
        return int(current_app.config.get("SIGNUP_TOKEN_MINUTES") or 15)
    except (TypeError, ValueError):
        return 15


def issue_signup_token(email: str) -> str:
    return create_access_token(
        identity=normalize_email(email),
        additional_claims={"purpose": SIGNUP_PURPOSE},
        expires_delta=timedelta(minutes=_signup_token_minutes()),
    )


def parse_signup_token(token: str) -> tuple[str | None, str | None]:
    if not token or not str(token).strip():
        return None, "auth.signupTokenInvalid"
    try:
        decoded = decode_token(token)
    except Exception:
        return None, "auth.signupTokenInvalid"

    if decoded.get("purpose") != SIGNUP_PURPOSE:
        return None, "auth.signupTokenInvalid"

    email = normalize_email(decoded.get("sub") or "")
    if not email:
        return None, "auth.signupTokenInvalid"
    return email, None
