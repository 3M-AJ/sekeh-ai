"""
User Profile Routes
====================

This module provides endpoints for managing the authenticated user's profile.

Available operations:

- Retrieve current user profile
- Update phone number (email is immutable without re-verification)
- Change password
- Delete account (cascade delete enabled)

All endpoints require JWT authentication.
"""

from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy.exc import IntegrityError

from chat_api.extensions import db
from chat_api.models.user import User
from chat_api.utils.response_utils import api_ok, api_error_from_key
from chat_api.service.auth_validators import (
    validate_phone_number,
    validate_password,
)
from flasgger import swag_from
from chat_api.service.docs_path import doc

users_bp = Blueprint("users", __name__)


@users_bp.route("/user/me", methods=["GET"])
@swag_from(doc("user", "get_me.yml"))
@jwt_required()
def get_me():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)

    if not user:
        return api_error_from_key("users.notFound")

    return api_ok(
        data={"user": user.to_dict()},
        message="ok",
    )


@users_bp.route("/user/me", methods=["PATCH"])
@swag_from(doc("user", "update_me.yml"))
@jwt_required()
def update_me():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)

    if not user:
        return api_error_from_key("users.notFound")

    data = request.get_json(silent=True) or {}

    if "email" in data and data.get("email") is not None:
        incoming = (data.get("email") or "").strip().lower()
        if incoming and incoming != (user.email or "").lower():
            return api_error_from_key("users.emailImmutable")

    if "username" in data and data.get("username") is not None:
        return api_error_from_key("validation.noValidFields")

    new_phone = data.get("phone_number")
    changed = False

    if new_phone is not None:
        err = validate_phone_number(new_phone)
        if err:
            return api_error_from_key(err)

        phone_value = new_phone.strip() if new_phone else None
        if phone_value:
            existing_phone = User.query.filter_by(phone_number=phone_value).first()
            if existing_phone and existing_phone.user_id != user.user_id:
                return api_error_from_key("users.phoneExists")
        user.phone_number = phone_value or None
        changed = True

    if not changed:
        return api_error_from_key("validation.noValidFields")

    try:
        db.session.commit()
        return api_ok(
            data={"user": user.to_dict()},
            message="Profile updated successfully",
        )
    except IntegrityError:
        db.session.rollback()
        return api_error_from_key("users.duplicateData")
    except Exception:
        db.session.rollback()
        return api_error_from_key("users.updateFailed")


@users_bp.route("/user/me/password", methods=["PATCH"])
@swag_from(doc("user", "change_password.yml"))
@jwt_required()
def change_password():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)

    if not user:
        return api_error_from_key("users.notFound")

    data = request.get_json(silent=True) or {}
    current_password = data.get("current_password")
    new_password = data.get("new_password")

    if not current_password or not new_password:
        return api_error_from_key("validation.passwordsRequired")

    if not user.check_password(current_password):
        return api_error_from_key("auth.wrongCurrentPassword")

    err = validate_password(new_password)
    if err:
        return api_error_from_key(err)

    user.set_password(new_password)

    try:
        db.session.commit()
        return api_ok(message="Password changed successfully")
    except Exception:
        db.session.rollback()
        return api_error_from_key("users.passwordUpdateFailed")


@users_bp.route("/user/me", methods=["DELETE"])
@swag_from(doc("user", "delete_account.yml"))
@jwt_required()
def delete_account():
    user_id = int(get_jwt_identity())
    user = db.session.get(User, user_id)

    if not user:
        return api_error_from_key("users.notFound")

    try:
        db.session.delete(user)
        db.session.commit()
        return api_ok(
            message="Account and all related history deleted successfully"
        )
    except Exception as e:
        db.session.rollback()
        return api_error_from_key(
            "users.deleteFailed", error=f"Error deleting account: {str(e)}"
        )
