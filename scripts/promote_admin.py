"""
Promote a user by Iranian phone number to the `admin` role.

Usage:
    python scripts/promote_admin.py
    python scripts/promote_admin.py --phone 09304339483
    python scripts/promote_admin.py --phone 09304339483 --no-create
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from chat_api import create_app  # noqa: E402
from chat_api.extensions import db  # noqa: E402
from chat_api.models import User  # noqa: E402
from chat_api.service.auth_validators import normalize_iranian_phone  # noqa: E402
from chat_api.service.phone_otp_auth import generate_unique_phone_username  # noqa: E402

DEFAULT_ADMIN_PHONE = "09304339483"


def promote_phone_to_admin(
    phone_number: str = DEFAULT_ADMIN_PHONE,
    *,
    create_if_missing: bool = True,
) -> tuple[User | None, str]:
    """
    Find a user matching `phone_number` (in any Iranian format) and promote them to `admin`.
    If not found and `create_if_missing=True`, creates a phone_otp admin user.

    Returns:
        (user_or_none, status_str) where status_str is "promoted" | "already_admin" | "created" | "not_found".
    """
    normalized = normalize_iranian_phone(phone_number)
    if not normalized:
        raise ValueError(f"Invalid Iranian mobile number: {phone_number}")

    variants = [
        normalized,
        f"+98{normalized[1:]}",
        f"98{normalized[1:]}",
        normalized[1:],
    ]
    user = User.query.filter(User.phone_number.in_(variants)).first()

    if user is None:
        if not create_if_missing:
            return None, "not_found"
        username = generate_unique_phone_username(
            normalized,
            lambda candidate: User.query.filter_by(username=candidate).first() is not None,
        )
        user = User(
            username=username,
            phone_number=normalized,
            auth_provider="phone_otp",
            password_hash=None,
            role="admin",
        )
        db.session.add(user)
        db.session.commit()
        return user, "created"

    changed = False
    if user.phone_number != normalized:
        user.phone_number = normalized
        changed = True

    if (user.role or "").lower() != "admin":
        user.role = "admin"
        db.session.commit()
        return user, "promoted"

    if changed:
        db.session.commit()

    return user, "already_admin"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Grant admin role to a user by Iranian phone number."
    )
    parser.add_argument(
        "--phone",
        default=os.getenv("ADMIN_BOOTSTRAP_PHONE", DEFAULT_ADMIN_PHONE),
        help=f"Iranian mobile number (default: {DEFAULT_ADMIN_PHONE})",
    )
    parser.add_argument(
        "--no-create",
        action="store_true",
        help="Do not create the user if no account with this phone number exists yet.",
    )
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        user, status = promote_phone_to_admin(
            args.phone,
            create_if_missing=not args.no_create,
        )
        if user is None:
            print(f"No user found for phone {args.phone}.")
            return 1
        print(
            f"[{status}] user_id={user.user_id} username={user.username} "
            f"phone={user.phone_number} role={user.role}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
