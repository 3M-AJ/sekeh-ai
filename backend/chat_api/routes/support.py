from flask import Blueprint, current_app, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from flasgger import swag_from

from ..extensions import db
from ..models import SupportTicket, TICKET_STATUSES, User
from ..service.audit_log import record_audit_log
from ..service.docs_path import doc
from ..service.support_service import (
    SupportDomainError,
    add_user_ticket_reply,
    create_support_ticket,
)
from ..utils.response_utils import api_error_from_key, api_ok

support_bp = Blueprint("support", __name__)


def _current_user() -> User | None:
    try:
        uid = int(get_jwt_identity())
    except (TypeError, ValueError):
        return None
    return db.session.get(User, uid)


@support_bp.route("/support/tickets", methods=["POST"])
@swag_from(doc("support", "create_ticket.yml"))
@jwt_required()
def create_ticket():
    user = _current_user()
    if not user:
        return api_error_from_key("auth.invalidUser")

    data = request.get_json(silent=True) or {}
    try:
        ticket = create_support_ticket(user, data)
        return api_ok(
            data={"ticket": ticket.to_dict(include_messages=True)},
            message="support ticket created",
            http_status=201,
        )
    except SupportDomainError as err:
        return api_error_from_key(err.error_key, params=err.params)
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("Support create_ticket error: %s", exc)
        return api_error_from_key("support.createFailed")


@support_bp.route("/support/tickets", methods=["GET"])
@swag_from(doc("support", "list_tickets.yml"))
@jwt_required()
def list_my_tickets():
    user = _current_user()
    if not user:
        return api_error_from_key("auth.invalidUser")

    try:
        status = (request.args.get("status") or "").strip().lower()
        page = max(int(request.args.get("page", 1)), 1)
        per_page = min(max(int(request.args.get("per_page", 20)), 1), 100)
    except (TypeError, ValueError):
        return api_error_from_key("validation.invalidPagination")

    if status and status not in TICKET_STATUSES:
        return api_error_from_key("support.invalidStatus")

    try:
        query = SupportTicket.query.filter_by(user_id=user.user_id)
        if status:
            query = query.filter(SupportTicket.status == status)

        total = query.count()
        tickets = (
            query.order_by(SupportTicket.updated_at.desc(), SupportTicket.ticket_id.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )
        return api_ok(
            data={
                "tickets": [t.to_dict(include_messages=False) for t in tickets],
                "total": total,
                "page": page,
                "pages": max(1, (total + per_page - 1) // per_page) if total else 0,
            },
            message="ok",
            http_status=200,
        )
    except Exception as exc:
        current_app.logger.exception("Support list_my_tickets error: %s", exc)
        return api_error_from_key("support.fetchFailed")


@support_bp.route("/support/tickets/<int:ticket_id>", methods=["GET"])
@swag_from(doc("support", "get_ticket.yml"))
@jwt_required()
def get_my_ticket(ticket_id: int):
    user = _current_user()
    if not user:
        return api_error_from_key("auth.invalidUser")

    ticket = SupportTicket.query.filter_by(
        ticket_id=ticket_id,
        user_id=user.user_id,
    ).first()
    if not ticket:
        return api_error_from_key("support.ticketNotFound")

    return api_ok(
        data={"ticket": ticket.to_dict(include_messages=True)},
        message="ok",
        http_status=200,
    )


@support_bp.route("/support/tickets/<int:ticket_id>/messages", methods=["POST"])
@swag_from(doc("support", "reply_ticket.yml"))
@jwt_required()
def reply_my_ticket(ticket_id: int):
    user = _current_user()
    if not user:
        return api_error_from_key("auth.invalidUser")

    ticket = SupportTicket.query.filter_by(
        ticket_id=ticket_id,
        user_id=user.user_id,
    ).first()
    if not ticket:
        return api_error_from_key("support.ticketNotFound")

    data = request.get_json(silent=True) or {}
    try:
        msg = add_user_ticket_reply(ticket, user, data.get("body"))
        return api_ok(
            data={
                "message": msg.to_dict(),
                "ticket": ticket.to_dict(include_messages=True),
            },
            message="reply sent",
            http_status=201,
        )
    except SupportDomainError as err:
        return api_error_from_key(err.error_key, params=err.params)
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("Support reply_my_ticket error: %s", exc)
        return api_error_from_key("support.replyFailed")


@support_bp.route("/support/tickets/<int:ticket_id>/close", methods=["PATCH"])
@swag_from(doc("support", "close_ticket.yml"))
@jwt_required()
def close_my_ticket(ticket_id: int):
    user = _current_user()
    if not user:
        return api_error_from_key("auth.invalidUser")

    ticket = SupportTicket.query.filter_by(
        ticket_id=ticket_id,
        user_id=user.user_id,
    ).first()
    if not ticket:
        return api_error_from_key("support.ticketNotFound")

    try:
        ticket.status = "closed"
        db.session.commit()
        record_audit_log(
            action="support.ticket.closed_by_user",
            category="support",
            level="info",
            actor=user,
            target_type="support_ticket",
            target_id=ticket.ticket_id,
            message=f"User closed ticket {ticket.ticket_code}",
        )
        return api_ok(
            data={"ticket": ticket.to_dict(include_messages=True)},
            message="ticket closed",
            http_status=200,
        )
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("Support close_my_ticket error: %s", exc)
        return api_error_from_key("support.updateFailed")
