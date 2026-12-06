from flask import Blueprint, current_app, request
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    jwt_required,
    get_jwt,
    get_jwt_identity,
)

from ..extensions import db
from chat_api.models import User, TokenBlocklist

from ..utils.response_utils import api_ok, api_error_from_key, normalize_email
from ..service.auth_validators import validate_email
from ..service.email_otp import request_signup_otp, verify_signup_otp
from ..service.signup import complete_signup
from ..service.signup_tokens import SIGNUP_PURPOSE, issue_signup_token

from flasgger import swag_from
from chat_api.service.docs_path import doc

auth_bp = Blueprint("auth", __name__)


def _db_unavailable_response(exc: Exception):
    current_app.logger.exception("Database error during auth: %s", exc)
    db.session.rollback()
    return api_error_from_key("generic.network")


def _token_payload(user: User) -> dict:
    return {
        "user": user.to_dict(),
        "access_token": create_access_token(identity=str(user.user_id)),
        "refresh_token": create_refresh_token(identity=str(user.user_id)),
        "token_type": "Bearer",
    }


@auth_bp.route("/auth/request-otp", methods=["POST"])
@swag_from(doc("auth", "request_otp.yml"))
def request_otp():
    data = request.get_json(silent=True) or {}
    email = normalize_email(data.get("email"))

    err = validate_email(email, required=True)
    if err:
        return api_error_from_key(err)

    try:
        payload, error_key = request_signup_otp(email)
    except (OperationalError, SQLAlchemyError) as exc:
        return _db_unavailable_response(exc)

    if error_key:
        return api_error_from_key(error_key)

    return api_ok(data=payload, message="verification code sent", http_status=200)


@auth_bp.route("/auth/verify-otp", methods=["POST"])
@swag_from(doc("auth", "verify_otp.yml"))
def verify_otp():
    data = request.get_json(silent=True) or {}
    email = normalize_email(data.get("email"))
    code = data.get("code") or data.get("otp") or ""

    err = validate_email(email, required=True)
    if err:
        return api_error_from_key(err)

    try:
        _row, error_key = verify_signup_otp(email, code)
    except (OperationalError, SQLAlchemyError) as exc:
        return _db_unavailable_response(exc)

    if error_key:
        return api_error_from_key(error_key)

    return api_ok(
        data={"email": email, "signup_token": issue_signup_token(email)},
        message="email verified",
        http_status=200,
    )


@auth_bp.route("/auth/complete-signup", methods=["POST"])
@swag_from(doc("auth", "complete_signup.yml"))
def complete_signup_route():
    data = request.get_json(silent=True) or {}
    signup_token = data.get("signup_token") or ""
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password")
    if confirm_password is None:
        confirm_password = data.get("confirm") or ""

    try:
        user, error_key = complete_signup(
            signup_token=signup_token,
            password=password,
            confirm_password=confirm_password,
        )
    except (OperationalError, SQLAlchemyError) as exc:
        return _db_unavailable_response(exc)

    if error_key:
        return api_error_from_key(error_key)

    return api_ok(
        data=_token_payload(user),
        message="user created",
        http_status=201,
    )


@auth_bp.route("/auth/login", methods=["POST"])
@swag_from(doc("auth", "login.yml"))
def login():
    data = request.get_json(silent=True) or {}
    email = normalize_email(data.get("email"))
    password = data.get("password") or ""

    if not email or not password:
        return api_error_from_key("auth.credentialsRequired")

    err = validate_email(email, required=True)
    if err:
        return api_error_from_key("auth.wrongUserInfo")

    try:
        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            return api_error_from_key("auth.wrongUserInfo")
    except (OperationalError, SQLAlchemyError) as exc:
        return _db_unavailable_response(exc)

    return api_ok(
        data=_token_payload(user),
        message="login successful",
        http_status=200,
    )


@auth_bp.route("/auth/refresh", methods=["POST"])
@swag_from(doc("auth", "refresh.yml"))
@jwt_required(refresh=True)
def refresh():
    user_id = get_jwt_identity()
    new_access = create_access_token(identity=str(user_id))

    return api_ok(
        data={"access_token": new_access, "token_type": "Bearer"},
        message="token refreshed",
        http_status=200,
    )


@auth_bp.route("/auth/logout", methods=["POST"])
@swag_from(doc("auth", "logout.yml"))
@jwt_required()
def logout():
    jwt_payload = get_jwt()
    jti = jwt_payload.get("jti")
    token_type = jwt_payload.get("type", "access")

    if not jti:
        return api_error_from_key("auth.invalidTokenPayload")

    if jwt_payload.get("purpose") == SIGNUP_PURPOSE:
        return api_error_from_key("auth.invalidToken")

    user_id = int(get_jwt_identity())
    db.session.add(TokenBlocklist(jti=jti, token_type=token_type, user_id=user_id))
    db.session.commit()

    return api_ok(data=None, message="logged out", http_status=200)
