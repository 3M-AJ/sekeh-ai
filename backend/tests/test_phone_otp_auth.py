from datetime import datetime, timedelta, timezone
import importlib
import os
import re
import tempfile

import pytest
from sqlalchemy import create_engine, inspect, text

from chat_api.extensions import db
from chat_api.models import PhoneOtpCode, User
from chat_api.service.auth_validators import normalize_iranian_phone, to_ascii_digits
from chat_api.service.otp_provider import (
    OtpDeliveryError,
    TerminalOtpProvider,
    generate_otp_code,
    get_otp_provider,
)


def _extract_printed_otp(stdout: str) -> str:
    match = re.search(r"\[SEKEH OTP\] Code\s*:\s*(\d{4,10})", stdout)
    assert match is not None, f"Expected OTP banner in stdout, got: {stdout!r}"
    return match.group(1)


def test_iranian_phone_normalization():
    assert to_ascii_digits("۰۹۱۲۳۴۵۶۷۸۹") == "09123456789"
    assert normalize_iranian_phone("09123456789") == "09123456789"
    assert normalize_iranian_phone("+989123456789") == "09123456789"
    assert normalize_iranian_phone("00989123456789") == "09123456789"
    assert normalize_iranian_phone("989123456789") == "09123456789"
    assert normalize_iranian_phone("9123456789") == "09123456789"
    assert normalize_iranian_phone("۰۹۱۲-۳۴۵-۶۷۸۹") == "09123456789"
    assert normalize_iranian_phone("02112345678") is None
    assert normalize_iranian_phone("0912345") is None
    assert normalize_iranian_phone("not-a-phone") is None


def test_otp_provider_generation_and_terminal_output(capsys):
    code = generate_otp_code(6)
    assert len(code) == 6
    assert code.isdigit()

    with pytest.raises(ValueError):
        generate_otp_code(3)

    provider = get_otp_provider("terminal")
    assert isinstance(provider, TerminalOtpProvider)
    provider.send_otp("09123456789", "654321", 120)

    captured = capsys.readouterr()
    assert "09123456789" in captured.out
    assert "654321" in captured.out

    with pytest.raises(OtpDeliveryError) as exc_info:
        get_otp_provider("unknown_sms_panel")
    assert exc_info.value.error_key == "auth.otpProviderNotConfigured"


def test_phone_otp_signup_terminal_print_and_login_flow(client, app, capsys):
    # 1. Request OTP with +98 format; code must be printed to terminal, NOT returned in JSON
    req_resp = client.post("/api/auth/otp/request", json={"phone_number": "+98 912 345 6789"})
    assert req_resp.status_code == 200
    req_body = req_resp.get_json()
    assert req_body["data"]["phone_number"] == "09123456789"
    assert req_body["data"]["code_length"] == 6
    assert "code" not in req_body["data"]

    printed_code = _extract_printed_otp(capsys.readouterr().out)

    # 2. Verify OTP creates user and issues valid JWT
    verify_resp = client.post(
        "/api/auth/otp/verify",
        json={"phone_number": "09123456789", "code": printed_code},
    )
    assert verify_resp.status_code == 200
    verify_data = verify_resp.get_json()["data"]
    assert verify_data["is_new_user"] is True
    assert verify_data["access_token"]
    assert verify_data["refresh_token"]
    assert verify_data["user"]["phone_number"] == "09123456789"
    assert verify_data["user"]["auth_provider"] == "phone_otp"
    assert verify_data["user"]["username"].startswith("user_09123456789")

    # 3. JWT works on /api/user/me
    me_resp = client.get(
        "/api/user/me",
        headers={"Authorization": f"Bearer {verify_data['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.get_json()["data"]["user"]["phone_number"] == "09123456789"

    # 4. Reusing consumed OTP fails
    reuse_resp = client.post(
        "/api/auth/otp/verify",
        json={"phone_number": "09123456789", "code": printed_code},
    )
    assert reuse_resp.status_code == 401
    assert reuse_resp.get_json()["errorKey"] == "auth.otpExpiredOrInvalid"

    # 5. Clear cooldown and log in again with Persian digits -> same user
    with app.app_context():
        PhoneOtpCode.query.filter_by(phone_number="09123456789").update(
            {"created_at": datetime.now(timezone.utc) - timedelta(seconds=120)}
        )
        db.session.commit()

    req2_resp = client.post("/api/auth/otp/request", json={"phone_number": "۰۹۱۲۳۴۵۶۷۸۹"})
    assert req2_resp.status_code == 200
    printed_code2 = _extract_printed_otp(capsys.readouterr().out)

    # Convert OTP to Persian digits to ensure Persian-digit OTP input also works
    persian_digits = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
    verify2_resp = client.post(
        "/api/auth/otp/verify",
        json={
            "phone_number": "۰۹۱۲۳۴۵۶۷۸۹",
            "code": printed_code2.translate(persian_digits),
        },
    )
    assert verify2_resp.status_code == 200
    verify2_data = verify2_resp.get_json()["data"]
    assert verify2_data["is_new_user"] is False
    assert verify2_data["user"]["user_id"] == verify_data["user"]["user_id"]


def test_phone_otp_links_existing_user_with_plus98_phone(client, app, capsys):
    with app.app_context():
        existing = User(
            username="existing_phone_user",
            phone_number="+989121112233",
            auth_provider="google",
            role="user",
        )
        db.session.add(existing)
        db.session.commit()
        existing_id = existing.user_id

    req_resp = client.post("/api/auth/otp/request", json={"phone_number": "09121112233"})
    assert req_resp.status_code == 200
    code = _extract_printed_otp(capsys.readouterr().out)

    verify_resp = client.post(
        "/api/auth/otp/verify",
        json={"phone_number": "09121112233", "code": code},
    )
    assert verify_resp.status_code == 200
    data = verify_resp.get_json()["data"]
    assert data["is_new_user"] is False
    assert data["user"]["user_id"] == existing_id
    assert data["user"]["phone_number"] == "09121112233"


def test_phone_otp_validation_cooldown_attempts_and_expiry(client, app, capsys):
    # Missing phone
    r1 = client.post("/api/auth/otp/request", json={})
    assert r1.status_code == 400
    assert r1.get_json()["errorKey"] == "auth.phoneRequired"

    # Invalid phone
    r2 = client.post("/api/auth/otp/request", json={"phone_number": "02188776655"})
    assert r2.status_code == 400
    assert r2.get_json()["errorKey"] == "auth.invalidIranianPhone"

    # Missing OTP code
    r3 = client.post("/api/auth/otp/verify", json={"phone_number": "09129998877"})
    assert r3.status_code == 400
    assert r3.get_json()["errorKey"] == "auth.otpCodeRequired"

    # Request OTP -> triggers cooldown on immediate second request
    app.config["OTP_MAX_ATTEMPTS"] = 2
    ok_req = client.post("/api/auth/otp/request", json={"phone_number": "09129998877"})
    assert ok_req.status_code == 200
    real_code = _extract_printed_otp(capsys.readouterr().out)

    cooldown_resp = client.post("/api/auth/otp/request", json={"phone_number": "09129998877"})
    assert cooldown_resp.status_code == 429
    cooldown_json = cooldown_resp.get_json()
    assert cooldown_json["errorKey"] == "auth.otpCooldown"
    assert cooldown_json["data"]["retry_after"] >= 1

    # Wrong OTP attempts exhaust limit
    wrong_code = "000000" if real_code != "000000" else "111111"
    bad1 = client.post(
        "/api/auth/otp/verify",
        json={"phone_number": "09129998877", "code": wrong_code},
    )
    assert bad1.status_code == 401
    assert bad1.get_json()["errorKey"] == "auth.otpInvalid"

    bad2 = client.post(
        "/api/auth/otp/verify",
        json={"phone_number": "09129998877", "code": wrong_code},
    )
    assert bad2.status_code == 429
    assert bad2.get_json()["errorKey"] == "auth.otpTooManyAttempts"

    # Expired OTP
    with app.app_context():
        PhoneOtpCode.query.filter_by(phone_number="09129998877").update(
            {"created_at": datetime.now(timezone.utc) - timedelta(seconds=200)}
        )
        db.session.commit()

    ok_req2 = client.post("/api/auth/otp/request", json={"phone_number": "09129998877"})
    assert ok_req2.status_code == 200
    expired_code = _extract_printed_otp(capsys.readouterr().out)

    with app.app_context():
        PhoneOtpCode.query.filter_by(
            phone_number="09129998877", consumed_at=None
        ).update({"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)})
        db.session.commit()

    exp_resp = client.post(
        "/api/auth/otp/verify",
        json={"phone_number": "09129998877", "code": expired_code},
    )
    assert exp_resp.status_code == 401
    assert exp_resp.get_json()["errorKey"] == "auth.otpExpired"

    # Unknown provider returns 503
    app.config["OTP_PROVIDER"] = "unconfigured_sms"
    with app.app_context():
        PhoneOtpCode.query.filter_by(phone_number="09129998877").update(
            {"created_at": datetime.now(timezone.utc) - timedelta(seconds=200)}
        )
        db.session.commit()
    prov_resp = client.post("/api/auth/otp/request", json={"phone_number": "09129998877"})
    assert prov_resp.status_code == 503
    assert prov_resp.get_json()["errorKey"] == "auth.otpProviderNotConfigured"


def test_migration_004_phone_otp_codes_is_idempotent():
    fd, path = tempfile.mkstemp(suffix=".sqlite")
    os.close(fd)
    engine = create_engine(f"sqlite:///{path}")
    try:
        mig = importlib.import_module("migrations.004_phone_otp_codes")
        for _ in range(2):
            with engine.begin() as conn:
                mig.upgrade(conn, inspect(conn), engine.dialect.name)

        with engine.begin() as conn:
            assert "phone_otp_codes" in inspect(conn).get_table_names()
            cols = {c["name"] for c in inspect(conn).get_columns("phone_otp_codes")}
            assert {
                "id",
                "phone_number",
                "code_hash",
                "attempts",
                "max_attempts",
                "created_at",
                "expires_at",
                "consumed_at",
            }.issubset(cols)
            conn.execute(
                text(
                    """
                    INSERT INTO phone_otp_codes
                        (phone_number, code_hash, attempts, max_attempts, created_at, expires_at, consumed_at)
                    VALUES
                        ('09123456789', 'abc', 0, 5, '2026-01-01 00:00:00', '2026-01-01 00:02:00', NULL)
                    """
                )
            )
            assert conn.execute(text("SELECT COUNT(*) FROM phone_otp_codes")).scalar() == 1
    finally:
        engine.dispose()
        if os.path.exists(path):
            os.remove(path)


def test_migration_005_makes_users_email_nullable_idempotently():
    fd, path = tempfile.mkstemp(suffix=".sqlite")
    os.close(fd)
    engine = create_engine(f"sqlite:///{path}")
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    CREATE TABLE users (
                        user_id INTEGER PRIMARY KEY,
                        google_id VARCHAR(255),
                        username VARCHAR(255) NOT NULL UNIQUE,
                        email VARCHAR(255) NOT NULL UNIQUE,
                        full_name VARCHAR(255),
                        avatar_url VARCHAR(512),
                        phone_number VARCHAR(20) UNIQUE,
                        auth_provider VARCHAR(32) NOT NULL DEFAULT 'google',
                        password_hash VARCHAR(255),
                        role VARCHAR(20) NOT NULL DEFAULT 'user',
                        created_at TIMESTAMP NOT NULL,
                        updated_at TIMESTAMP NOT NULL
                    )
                    """
                )
            )

        mig = importlib.import_module("migrations.005_nullable_user_email")
        for _ in range(2):
            with engine.begin() as conn:
                mig.upgrade(conn, inspect(conn), engine.dialect.name)

        with engine.begin() as conn:
            cols = {c["name"]: c for c in inspect(conn).get_columns("users")}
            assert cols["email"]["nullable"] is True

            conn.execute(
                text(
                    """
                    INSERT INTO users (user_id, username, email, phone_number, auth_provider, password_hash, role, created_at, updated_at)
                    VALUES (1, 'user_09304339483', NULL, '09304339483', 'phone_otp', NULL, 'user', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
                    """
                )
            )
            assert conn.execute(text("SELECT COUNT(*) FROM users")).scalar() == 1
    finally:
        engine.dispose()
        if os.path.exists(path):
            os.remove(path)
