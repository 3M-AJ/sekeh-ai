"""
Iranian mobile phone OTP authentication service.

Handles OTP issuance (with cooldown enforcement), constant-time verification,
attempt limiting, expiration, and automatic user lookup/creation.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import logging
import math
import secrets
from typing import Mapping

from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import PhoneOtpCode, User
from .auth_validators import normalize_iranian_phone, to_ascii_digits
from .otp_provider import OtpDeliveryError, issue_and_send_otp


logger = logging.getLogger(__name__)


class PhoneOtpAuthError(Exception):
    """Domain error mapped directly to an error catalog key."""

    def __init__(
        self,
        error_key: str,
        *,
        params: dict | None = None,
        data: dict | None = None,
    ):
        super().__init__(error_key)
        self.error_key = error_key
        self.params = params
        self.data = data


def _ensure_utc(dt: datetime) -> datetime:
    """Attach UTC tzinfo when naive (SQLite drops timezone info on read)."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _otp_hmac_secret(config: Mapping) -> str:
    return str(
        config.get("JWT_SECRET_KEY")
        or config.get("SECRET_KEY")
        or "sekeh-otp-dev-secret"
    )


def _hash_otp_code(phone_number: str, code: str, secret: str) -> str:
    payload = f"{phone_number}:{code}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def _is_bootstrap_admin_phone(phone_number: str, config: Mapping) -> bool:
    raw_list = config.get("ADMIN_PHONE_NUMBERS", "09304339483")
    if isinstance(raw_list, str):
        candidates = [p.strip() for p in raw_list.split(",") if p.strip()]
    elif isinstance(raw_list, (list, tuple, set)):
        candidates = [str(p).strip() for p in raw_list if str(p).strip()]
    else:
        candidates = ["09304339483"]

    normalized_admins = {
        norm
        for c in candidates
        if (norm := normalize_iranian_phone(c)) is not None
    }
    return phone_number in normalized_admins


def generate_unique_phone_username(phone_number: str, exists_fn) -> str:
    """Generate a unique, validator-compatible username for a phone-OTP user."""
    base = f"user_{phone_number}"
    candidate = base
    for _ in range(20):
        if not exists_fn(candidate):
            return candidate
        candidate = f"{base}_{secrets.token_hex(2)}"
    return f"user_{secrets.token_hex(6)}"


def _require_iranian_phone(raw_phone: str | None) -> str:
    if raw_phone is None or not str(raw_phone).strip():
        raise PhoneOtpAuthError("auth.phoneRequired")
    normalized = normalize_iranian_phone(str(raw_phone))
    if not normalized:
        raise PhoneOtpAuthError("auth.invalidIranianPhone")
    return normalized


def request_phone_otp(raw_phone: str | None, *, config: Mapping) -> dict:
    """Validate an Iranian phone number, enforce cooldown, issue and send OTP."""
    phone_number = _require_iranian_phone(raw_phone)

    code_length = int(config.get("OTP_CODE_LENGTH") or 6)
    ttl_seconds = int(config.get("OTP_TTL_SECONDS") or 120)
    cooldown_seconds = int(config.get("OTP_RESEND_COOLDOWN_SECONDS") or 60)
    max_attempts = int(config.get("OTP_MAX_ATTEMPTS") or 5)
    provider_name = config.get("OTP_PROVIDER") or "terminal"
    secret = _otp_hmac_secret(config)

    now = datetime.now(timezone.utc)

    latest = (
        PhoneOtpCode.query.filter_by(phone_number=phone_number)
        .order_by(PhoneOtpCode.created_at.desc(), PhoneOtpCode.id.desc())
        .first()
    )
    if latest is not None and cooldown_seconds > 0:
        elapsed = (now - _ensure_utc(latest.created_at)).total_seconds()
        if elapsed < cooldown_seconds:
            retry_after = max(1, int(math.ceil(cooldown_seconds - elapsed)))
            raise PhoneOtpAuthError(
                "auth.otpCooldown",
                params={"seconds": retry_after},
                data={"retry_after": retry_after},
            )

    # Invalidate previous active codes for this phone before issuing a fresh one.
    PhoneOtpCode.query.filter(
        PhoneOtpCode.phone_number == phone_number,
        PhoneOtpCode.consumed_at.is_(None),
    ).update({"consumed_at": now}, synchronize_session=False)

    try:
        code = issue_and_send_otp(
            phone_number,
            length=code_length,
            expires_in_seconds=ttl_seconds,
            provider_name=provider_name,
        )
    except OtpDeliveryError as exc:
        db.session.rollback()
        raise PhoneOtpAuthError(exc.error_key) from exc

    record = PhoneOtpCode(
        phone_number=phone_number,
        code_hash=_hash_otp_code(phone_number, code, secret),
        attempts=0,
        max_attempts=max_attempts,
        created_at=now,
        expires_at=now + timedelta(seconds=ttl_seconds),
        consumed_at=None,
    )
    db.session.add(record)
    db.session.commit()

    return {
        "phone_number": phone_number,
        "expires_in": ttl_seconds,
        "resend_after": cooldown_seconds,
        "code_length": code_length,
    }


def verify_phone_otp(
    raw_phone: str | None,
    raw_code: str | None,
    *,
    config: Mapping,
) -> tuple[User, bool]:
    """Verify an OTP code for an Iranian mobile phone and return (user, is_new_user)."""
    phone_number = _require_iranian_phone(raw_phone)
    code_length = int(config.get("OTP_CODE_LENGTH") or 6)
    secret = _otp_hmac_secret(config)

    code = to_ascii_digits(str(raw_code or "")).strip()
    if not code:
        raise PhoneOtpAuthError("auth.otpCodeRequired")
    if not code.isdigit() or len(code) != code_length:
        raise PhoneOtpAuthError("auth.otpInvalid")

    now = datetime.now(timezone.utc)
    record = (
        PhoneOtpCode.query.filter(
            PhoneOtpCode.phone_number == phone_number,
            PhoneOtpCode.consumed_at.is_(None),
        )
        .order_by(PhoneOtpCode.created_at.desc(), PhoneOtpCode.id.desc())
        .first()
    )
    if record is None:
        raise PhoneOtpAuthError("auth.otpExpiredOrInvalid")

    if _ensure_utc(record.expires_at) <= now:
        record.consumed_at = now
        db.session.commit()
        raise PhoneOtpAuthError("auth.otpExpired")

    if record.attempts >= record.max_attempts:
        record.consumed_at = now
        db.session.commit()
        raise PhoneOtpAuthError("auth.otpTooManyAttempts")

    expected_hash = _hash_otp_code(phone_number, code, secret)
    if not hmac.compare_digest(record.code_hash, expected_hash):
        record.attempts += 1
        exhausted = record.attempts >= record.max_attempts
        if exhausted:
            record.consumed_at = now
        db.session.commit()
        raise PhoneOtpAuthError(
            "auth.otpTooManyAttempts" if exhausted else "auth.otpInvalid"
        )

    record.consumed_at = now

    phone_variants = [
        phone_number,
        f"+98{phone_number[1:]}",
        f"98{phone_number[1:]}",
    ]
    user = User.query.filter(User.phone_number.in_(phone_variants)).first()
    is_new_user = False

    should_be_admin = _is_bootstrap_admin_phone(phone_number, config)

    if user is None:
        is_new_user = True
        username = generate_unique_phone_username(
            phone_number,
            lambda candidate: User.query.filter_by(username=candidate).first() is not None,
        )
        user = User(
            username=username,
            phone_number=phone_number,
            auth_provider="phone_otp",
            password_hash=None,
            role="admin" if should_be_admin else "user",
        )
        db.session.add(user)
    else:
        if user.phone_number != phone_number:
            user.phone_number = phone_number
        if should_be_admin and (user.role or "").lower() != "admin":
            user.role = "admin"

    try:
        db.session.commit()
    except IntegrityError as exc:
        logger.exception("Failed to commit phone OTP login for phone=%s", phone_number)
        db.session.rollback()
        raise PhoneOtpAuthError("auth.otpAuthFailed") from exc

    return user, is_new_user
