"""Account creation after a verified signup token."""
from __future__ import annotations

from sqlalchemy.exc import IntegrityError

from chat_api.extensions import db
from chat_api.models import User
from chat_api.service.auth_validators import validate_password
from chat_api.service.signup_tokens import parse_signup_token
from chat_api.utils.response_utils import normalize_email


def complete_signup(
    *,
    signup_token: str,
    password: str,
    confirm_password: str,
) -> tuple[User | None, str | tuple | None]:
    """
    Validate signup token + passwords and create the user.

    Returns (user, error_key_or_validator_tuple).
    """
    email, token_err = parse_signup_token(signup_token)
    if token_err:
        return None, token_err

    if password != confirm_password:
        return None, "auth.passwordMismatch"

    err = validate_password(password)
    if err:
        return None, err

    email = normalize_email(email or "")
    if User.query.filter_by(email=email).first():
        return None, "auth.emailExists"

    user = User(email=email)
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return None, "auth.emailExists"

    return user, None
