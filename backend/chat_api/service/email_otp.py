"""OTP generation, storage, and verification for email signup."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from flask import current_app

from chat_api.extensions import db
from chat_api.models import EmailOtp, User
from chat_api.service.mailer import is_dev_email_mode, send_otp_email
from chat_api.service.signup_tokens import SIGNUP_PURPOSE, issue_signup_token
from chat_api.utils.response_utils import normalize_email

PURPOSE_SIGNUP = SIGNUP_PURPOSE


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _otp_secret() -> str:
    return (
        current_app.config.get("SECRET_KEY")
        or current_app.config.get("JWT_SECRET_KEY")
        or "dev-secret"
    )


def hash_otp(code: str) -> str:
    return hmac.new(
        _otp_secret().encode("utf-8"),
        code.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def generate_otp_code() -> str:
    length = int(current_app.config.get("OTP_LENGTH") or 6)
    length = max(4, min(length, 10))
    # Cryptographically strong numeric code with leading zeros preserved
    upper = 10**length
    return str(secrets.randbelow(upper)).zfill(length)


def _cfg_int(name: str, default: int) -> int:
    raw = current_app.config.get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except (TypeError, ValueError):
        return default


def _skip_signup_otp_enabled() -> bool:
    return bool(current_app.config.get("SKIP_SIGNUP_OTP"))


def request_signup_otp(email: str) -> tuple[dict | None, str | None]:
    """
    Create/replace a signup OTP for email and send it.

    Returns (payload, error_key).
    payload may include dev_otp when EMAIL_MODE=dev.
    When SKIP_SIGNUP_OTP is enabled, returns a signup_token immediately
    (no email send / OTP storage).
    """
    email = normalize_email(email)
    if User.query.filter_by(email=email).first():
        return None, "auth.emailExists"

    if _skip_signup_otp_enabled():
        return {
            "email": email,
            "signup_token": issue_signup_token(email),
            "otp_skipped": True,
        }, None

    existing = (
        EmailOtp.query.filter_by(email=email, purpose=PURPOSE_SIGNUP)
        .filter(EmailOtp.consumed_at.is_(None))
        .order_by(EmailOtp.created_at.desc())
        .first()
    )
    now = _now()
    resend_seconds = _cfg_int("OTP_RESEND_SECONDS", 60)
    if existing and existing.last_sent_at:
        last = existing.last_sent_at
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        elapsed = (now - last).total_seconds()
        if elapsed < resend_seconds:
            return None, "auth.otpResendCooldown"

    # Invalidate prior pending OTPs for this email/purpose
    pending = (
        EmailOtp.query.filter_by(email=email, purpose=PURPOSE_SIGNUP)
        .filter(EmailOtp.consumed_at.is_(None))
        .all()
    )
    for row in pending:
        row.consumed_at = now

    code = generate_otp_code()
    ttl = _cfg_int("OTP_TTL_SECONDS", 600)
    row = EmailOtp(
        email=email,
        purpose=PURPOSE_SIGNUP,
        code_hash=hash_otp(code),
        expires_at=now + timedelta(seconds=ttl),
        consumed_at=None,
        attempt_count=0,
        last_sent_at=now,
        created_at=now,
    )
    db.session.add(row)

    ok, err = send_otp_email(email, code)
    if not ok:
        db.session.rollback()
        return None, err or "auth.emailSendFailed"

    db.session.commit()

    payload: dict = {"email": email}
    if is_dev_email_mode():
        payload["dev_otp"] = code
    return payload, None


def verify_signup_otp(email: str, code: str) -> tuple[EmailOtp | None, str | None]:
    """
    Validate OTP. On success marks it consumed and returns the row.
    """
    email = normalize_email(email)
    code = (code or "").strip()
    if not code:
        return None, "auth.otpInvalid"

    row = (
        EmailOtp.query.filter_by(email=email, purpose=PURPOSE_SIGNUP)
        .filter(EmailOtp.consumed_at.is_(None))
        .order_by(EmailOtp.created_at.desc())
        .first()
    )
    if not row:
        return None, "auth.otpInvalid"

    now = _now()
    expires = row.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < now:
        return None, "auth.otpExpired"

    max_attempts = _cfg_int("OTP_MAX_ATTEMPTS", 5)
    if row.attempt_count >= max_attempts:
        return None, "auth.otpTooManyAttempts"

    if not hmac.compare_digest(row.code_hash, hash_otp(code)):
        row.attempt_count = int(row.attempt_count or 0) + 1
        db.session.commit()
        if row.attempt_count >= max_attempts:
            return None, "auth.otpTooManyAttempts"
        return None, "auth.otpInvalid"

    row.consumed_at = now
    db.session.commit()
    return row, None
