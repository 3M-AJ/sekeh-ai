"""
OTP generation and delivery provider abstraction.

Currently ships with ``TerminalOtpProvider`` which automatically generates a
cryptographically secure numeric OTP and prints it clearly to stdout so
developers can log in locally without an SMS gateway.

To connect a real Iranian SMS panel later (e.g., Kavenegar, Melipayamak,
SMS.ir, FarazSMS):
  1. Subclass ``OtpProvider`` (for example, ``SmsPanelOtpProvider``) and
     implement ``send_otp(self, phone_number, code, expires_in_seconds)``.
  2. Read your API key / sender line / template name from ``os.getenv(...)``
     (never hardcode secrets).
  3. Register the new provider name in ``get_otp_provider()`` and set
     ``OTP_PROVIDER=<your-provider>`` in ``backend/.env``.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
import logging
import secrets


logger = logging.getLogger(__name__)


class OtpDeliveryError(Exception):
    """Raised when an OTP provider is misconfigured or fails to dispatch."""

    def __init__(self, error_key: str = "auth.otpSendFailed", detail: str | None = None):
        super().__init__(detail or error_key)
        self.error_key = error_key
        self.detail = detail


def generate_otp_code(length: int = 6) -> str:
    """Generate a cryptographically secure numeric OTP code of ``length`` digits."""
    if length < 4:
        raise ValueError("OTP code length must be at least 4 digits.")
    return "".join(secrets.choice("0123456789") for _ in range(length))


class OtpProvider(ABC):
    """Interface for OTP delivery backends (terminal logger, SMS panel, etc.)."""

    @abstractmethod
    def send_otp(self, phone_number: str, code: str, expires_in_seconds: int) -> None:
        """Deliver ``code`` to ``phone_number``."""


class TerminalOtpProvider(OtpProvider):
    """Development OTP provider that prints generated OTP codes to the terminal."""

    def send_otp(self, phone_number: str, code: str, expires_in_seconds: int) -> None:
        banner = (
            "\n"
            "==================================================\n"
            f"[SEKEH OTP] Phone: {phone_number}\n"
            f"[SEKEH OTP] Code : {code}\n"
            f"[SEKEH OTP] Valid: {expires_in_seconds}s\n"
            "==================================================\n"
        )
        print(banner, flush=True)
        logger.info(
            "Issued terminal OTP for phone=%s (expires_in=%ss)",
            phone_number,
            expires_in_seconds,
        )


# Example template for plugging in an Iranian SMS panel later:
#
# class SmsPanelOtpProvider(OtpProvider):
#     def __init__(self, api_key: str, template_id: str):
#         self.api_key = api_key
#         self.template_id = template_id
#
#     def send_otp(self, phone_number: str, code: str, expires_in_seconds: int) -> None:
#         # Call your SMS panel HTTP API (e.g., Kavenegar / SMS.ir / Melipayamak)
#         # and raise OtpDeliveryError("auth.otpSendFailed", ...) on failure.
#         raise NotImplementedError


def get_otp_provider(provider_name: str | None = None) -> OtpProvider:
    """Resolve the active OTP delivery provider by configured name."""
    normalized = (provider_name or "terminal").strip().lower()
    if normalized == "terminal":
        return TerminalOtpProvider()
    raise OtpDeliveryError(
        "auth.otpProviderNotConfigured",
        f"Unsupported OTP provider: {normalized}",
    )


def issue_and_send_otp(
    phone_number: str,
    *,
    length: int = 6,
    expires_in_seconds: int = 120,
    provider_name: str | None = None,
) -> str:
    """Generate a new OTP code, dispatch it via the configured provider, and return it."""
    code = generate_otp_code(length)
    provider = get_otp_provider(provider_name)
    provider.send_otp(phone_number, code, expires_in_seconds)
    return code
