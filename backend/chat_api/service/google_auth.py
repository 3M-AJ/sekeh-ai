"""
Google OAuth token verification service for Gmail-only authentication.

Supports verifying either:
  - Google OAuth2 `access_token` (from GIS `initTokenClient`)
  - Google OIDC `id_token` (from GIS `id.initialize`)

In both cases, the token audience (`aud`/`azp`) is strictly validated against
`GOOGLE_CLIENT_ID` and `email_verified` must be true.
"""
from __future__ import annotations

import re
import secrets
import requests


GOOGLE_TOKENINFO_URL = "https://www.googleapis.com/oauth2/v3/tokeninfo"
GOOGLE_ID_TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"
VALID_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


class GoogleAuthError(Exception):
    def __init__(self, error_key: str, detail: str | None = None):
        super().__init__(detail or error_key)
        self.error_key = error_key
        self.detail = detail


def _is_truthy_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return False


def verify_google_token(
    *,
    access_token: str | None = None,
    id_token: str | None = None,
    expected_client_id: str = "",
    timeout: int = 10,
) -> dict[str, str | None]:
    """Verify a Google access_token or id_token and return normalized profile claims."""
    if not expected_client_id:
        raise GoogleAuthError("auth.googleNotConfigured")

    access_token = (access_token or "").strip()
    id_token = (id_token or "").strip()

    if not access_token and not id_token:
        raise GoogleAuthError("auth.googleTokenRequired")

    try:
        if id_token:
            resp = requests.get(
                GOOGLE_ID_TOKENINFO_URL,
                params={"id_token": id_token},
                timeout=timeout,
            )
            if resp.status_code != 200:
                raise GoogleAuthError("auth.googleTokenInvalid")

            info = resp.json()
            aud = (info.get("aud") or "").strip()
            iss = (info.get("iss") or "").strip()
            if aud != expected_client_id or (iss and iss not in VALID_ISSUERS):
                raise GoogleAuthError("auth.googleTokenInvalid")

            sub = (info.get("sub") or "").strip()
            email = (info.get("email") or "").strip().lower()
            email_verified = _is_truthy_bool(info.get("email_verified"))
            full_name = (info.get("name") or "").strip() or None
            avatar_url = (info.get("picture") or "").strip() or None
        else:
            # 1. Verify access token audience via tokeninfo
            token_resp = requests.get(
                GOOGLE_TOKENINFO_URL,
                params={"access_token": access_token},
                timeout=timeout,
            )
            if token_resp.status_code != 200:
                raise GoogleAuthError("auth.googleTokenInvalid")

            token_info = token_resp.json()
            aud = (token_info.get("aud") or token_info.get("azp") or "").strip()
            if aud != expected_client_id:
                raise GoogleAuthError("auth.googleTokenInvalid")

            # 2. Fetch full user profile via userinfo
            user_resp = requests.get(
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=timeout,
            )
            if user_resp.status_code != 200:
                raise GoogleAuthError("auth.googleTokenInvalid")

            info = user_resp.json()
            sub = (info.get("sub") or token_info.get("sub") or "").strip()
            email = (info.get("email") or token_info.get("email") or "").strip().lower()
            email_verified = _is_truthy_bool(
                info.get("email_verified", token_info.get("email_verified"))
            )
            full_name = (info.get("name") or "").strip() or None
            avatar_url = (info.get("picture") or "").strip() or None

    except GoogleAuthError:
        raise
    except requests.RequestException as exc:
        raise GoogleAuthError("auth.googleAuthFailed", str(exc)) from exc
    except Exception as exc:
        raise GoogleAuthError("auth.googleAuthFailed", str(exc)) from exc

    if not sub or not email:
        raise GoogleAuthError("auth.googleTokenInvalid")

    if not email_verified:
        raise GoogleAuthError("auth.googleEmailUnverified")

    return {
        "sub": sub,
        "email": email,
        "full_name": full_name,
        "avatar_url": avatar_url,
    }


def generate_unique_username(email: str, exists_fn) -> str:
    """Derive a clean, unique username from a Google email address."""
    local_part = (email.split("@")[0] if "@" in email else email).lower()
    cleaned = re.sub(r"[^a-z0-9._-]+", "_", local_part).strip("._-")
    if not cleaned or not cleaned[0].isalnum():
        cleaned = f"user_{cleaned}" if cleaned else "user"
    if len(cleaned) < 3:
        cleaned = f"{cleaned}_user"
    base = cleaned[:24]

    candidate = base
    for _ in range(20):
        if not exists_fn(candidate):
            return candidate
        suffix = secrets.token_hex(2)
        candidate = f"{base[:27]}_{suffix}"

    return f"user_{secrets.token_hex(6)}"
