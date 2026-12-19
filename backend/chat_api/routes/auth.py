from flask import Blueprint, current_app, request
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    jwt_required,
    get_jwt,
    get_jwt_identity,
)

from ..extensions import db
from chat_api.models import User, TokenBlocklist

from ..utils.response_utils import api_ok, api_error_from_key
from ..service.google_auth import (
    GoogleAuthError,
    verify_google_token,
    generate_unique_username,
)
from ..service.phone_otp_auth import (
    PhoneOtpAuthError,
    request_phone_otp,
    verify_phone_otp,
)
from ..service.audit_log import record_audit_log

from flasgger import swag_from
from chat_api.service.docs_path import doc

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/auth/google", methods=["POST"])
@swag_from(doc("auth", "google.yml"))
def google_auth():
    """
    Unified Google OAuth login & sign-up endpoint.
    This is the sole authentication mechanism for the application.
    """
    data = request.get_json(silent=True) or {}
    access_token_in = data.get("access_token")
    id_token_in = data.get("id_token") or data.get("credential")

    expected_client_id = (current_app.config.get("GOOGLE_CLIENT_ID") or "").strip()

    try:
        profile = verify_google_token(
            access_token=access_token_in,
            id_token=id_token_in,
            expected_client_id=expected_client_id,
        )
    except GoogleAuthError as err:
        return api_error_from_key(err.error_key)

    google_sub = profile["sub"]
    email = profile["email"]
    full_name = profile["full_name"]
    avatar_url = profile["avatar_url"]

    is_new_user = False

    # 1. Look up by immutable Google subject ID
    user = User.query.filter_by(google_id=google_sub).first()

    # 2. If not found, link an existing user that matches the verified email
    if not user:
        user = User.query.filter(func.lower(User.email) == email).first()
        if user:
            user.google_id = google_sub
            user.auth_provider = "google"
            if full_name and not user.full_name:
                user.full_name = full_name
            if avatar_url:
                user.avatar_url = avatar_url

    # 3. Otherwise create a brand new account automatically
    if not user:
        is_new_user = True
        username = generate_unique_username(
            email,
            lambda candidate: User.query.filter_by(username=candidate).first() is not None,
        )
        user = User(
            google_id=google_sub,
            username=username,
            email=email,
            full_name=full_name,
            avatar_url=avatar_url,
            auth_provider="google",
            password_hash=None,
            role="user",
        )
        db.session.add(user)
    else:
        # Keep Google profile details fresh on login
        if email and user.email != email:
            user.email = email
        if full_name and not user.full_name:
            user.full_name = full_name
        if avatar_url:
            user.avatar_url = avatar_url

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return api_error_from_key("auth.googleAuthFailed")

    access_token = create_access_token(identity=str(user.user_id))
    refresh_token = create_refresh_token(identity=str(user.user_id))

    record_audit_log(
        action="auth.google_login",
        category="auth",
        level="info",
        actor=user,
        target_type="user",
        target_id=user.user_id,
        message=f"Google login ({'new user' if is_new_user else 'existing user'})",
        details={"is_new_user": is_new_user, "role": user.role},
    )

    return api_ok(
        data={
            "user": user.to_dict(),
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "Bearer",
            "is_new_user": is_new_user,
        },
        message="google login successful",
        http_status=200,
    )


@auth_bp.route("/auth/otp/request", methods=["POST"])
@swag_from(doc("auth", "otp_request.yml"))
def otp_request():
    """
    Request a one-time verification code (OTP) for an Iranian mobile phone number.
    """
    data = request.get_json(silent=True) or {}
    phone_number = data.get("phone_number")

    try:
        result = request_phone_otp(phone_number, config=current_app.config)
    except PhoneOtpAuthError as err:
        record_audit_log(
            action="auth.otp_request_failed",
            category="auth",
            level="warning",
            error_key=err.error_key,
            message=f"OTP request rejected: {err.error_key}",
            details={"phone_number": phone_number},
        )
        return api_error_from_key(err.error_key, params=err.params, data=err.data)

    record_audit_log(
        action="auth.otp_requested",
        category="auth",
        level="info",
        message="OTP requested",
        details={"phone_number": result.get("phone_number")},
    )

    return api_ok(
        data=result,
        message="otp sent",
        http_status=200,
    )


@auth_bp.route("/auth/otp/verify", methods=["POST"])
@swag_from(doc("auth", "otp_verify.yml"))
def otp_verify():
    """
    Verify an Iranian mobile phone OTP code and sign in or register the user.
    """
    data = request.get_json(silent=True) or {}
    phone_number = data.get("phone_number")
    code = data.get("code")

    try:
        user, is_new_user = verify_phone_otp(
            phone_number,
            code,
            config=current_app.config,
        )
    except PhoneOtpAuthError as err:
        record_audit_log(
            action="auth.otp_verify_failed",
            category="auth",
            level="warning",
            error_key=err.error_key,
            message=f"OTP verification failed: {err.error_key}",
            details={"phone_number": phone_number},
        )
        return api_error_from_key(err.error_key, params=err.params, data=err.data)

    access_token = create_access_token(identity=str(user.user_id))
    refresh_token = create_refresh_token(identity=str(user.user_id))

    record_audit_log(
        action="auth.otp_login",
        category="auth",
        level="info",
        actor=user,
        target_type="user",
        target_id=user.user_id,
        message=f"Phone OTP login ({'new user' if is_new_user else 'existing user'})",
        details={"is_new_user": is_new_user, "role": user.role},
    )

    return api_ok(
        data={
            "user": user.to_dict(),
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "Bearer",
            "is_new_user": is_new_user,
        },
        message="otp login successful",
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
    user_id = int(get_jwt_identity())

    if not jti:
        return api_error_from_key("auth.invalidTokenPayload")

    db.session.add(TokenBlocklist(jti=jti, token_type=token_type, user_id=user_id))
    db.session.commit()

    record_audit_log(
        action="auth.logout",
        category="auth",
        level="info",
        target_type="user",
        target_id=user_id,
        message="User logged out",
    )

    return api_ok(data=None, message="logged out", http_status=200)
