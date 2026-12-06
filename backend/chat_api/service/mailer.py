"""Outbound email helpers. Dev mode logs OTPs; Resend mode sends via HTTP API."""
from __future__ import annotations

import logging
import math

import requests
from flask import current_app

logger = logging.getLogger(__name__)


def send_otp_email(email: str, code: str) -> tuple[bool, str | None]:
    """
    Deliver an OTP email.

    Returns (ok, error_key_or_none).
    In EMAIL_MODE=dev, always succeeds after logging the code.
    """
    mode = (current_app.config.get("EMAIL_MODE") or "dev").strip().lower()
    if mode == "dev":
        logger.info("DEV OTP for %s: %s", email, code)
        current_app.logger.info("DEV OTP for %s: %s", email, code)
        return True, None

    if mode != "resend":
        current_app.logger.error("Unknown EMAIL_MODE=%s", mode)
        return False, "auth.emailSendFailed"

    api_key = (current_app.config.get("RESEND_API_KEY") or "").strip()
    from_addr = (current_app.config.get("EMAIL_FROM") or "").strip()
    if not api_key or not from_addr:
        current_app.logger.error("Resend misconfigured: RESEND_API_KEY or EMAIL_FROM missing")
        return False, "auth.emailSendFailed"

    ttl_seconds = current_app.config.get("OTP_TTL_SECONDS") or 600
    try:
        expires_minutes = max(1, int(math.ceil(int(ttl_seconds) / 60)))
    except (TypeError, ValueError):
        expires_minutes = 10

    template_id = (current_app.config.get("RESEND_OTP_TEMPLATE_ID") or "signup-otp").strip()

    payload: dict = {
        "from": from_addr,
        "to": [email],
    }
    if template_id:
        payload["template"] = {
            "id": template_id,
            "variables": {
                "OTP_CODE": str(code),
                "EXPIRES_MINUTES": expires_minutes,
            },
        }
    else:
        payload["subject"] = "Your Sekeh AI verification code"
        payload["text"] = (
            f"Your Sekeh AI verification code is {code}. "
            f"It expires in {expires_minutes} minutes."
        )

    try:
        resp = requests.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=15,
        )
        if resp.status_code >= 400:
            current_app.logger.error(
                "Resend send failed status=%s body=%s", resp.status_code, resp.text
            )
            return False, "auth.emailSendFailed"
        return True, None
    except Exception as e:
        current_app.logger.exception("Resend send error: %s", e)
        return False, "auth.emailSendFailed"


def is_dev_email_mode() -> bool:
    return (current_app.config.get("EMAIL_MODE") or "dev").strip().lower() == "dev"
