"""
Support ticket domain service for Contact Us and Admin Ticket Management.
"""
from __future__ import annotations

from datetime import datetime, timezone

from ..extensions import db
from ..models import (
    SupportTicket,
    SupportTicketMessage,
    TICKET_CATEGORIES,
    TICKET_PRIORITIES,
    TICKET_STATUSES,
    User,
)
from .audit_log import record_audit_log
from .auth_validators import normalize_iranian_phone, validate_email


class SupportDomainError(Exception):
    def __init__(self, error_key: str, *, params: dict | None = None):
        super().__init__(error_key)
        self.error_key = error_key
        self.params = params


def _sender_display_name(user: User | None) -> str:
    if not user:
        return "System"
    return (user.full_name or user.username or f"User #{user.user_id}")[:255]


def validate_ticket_create_payload(data: dict) -> dict:
    subject = str(data.get("subject") or "").strip()
    if not subject:
        raise SupportDomainError("support.subjectRequired")
    if len(subject) > 200:
        raise SupportDomainError("support.subjectTooLong")

    message = str(data.get("message") or "").strip()
    if not message:
        raise SupportDomainError("support.messageRequired")
    if len(message) > 4000:
        raise SupportDomainError("support.messageTooLong")

    category = str(data.get("category") or "general").strip().lower()
    if category not in TICKET_CATEGORIES:
        raise SupportDomainError("support.invalidCategory")

    priority = str(data.get("priority") or "normal").strip().lower()
    if priority not in TICKET_PRIORITIES:
        raise SupportDomainError("support.invalidPriority")

    contact_email = str(data.get("contact_email") or "").strip() or None
    if contact_email:
        email_err = validate_email(contact_email)
        if email_err:
            key = email_err[0] if isinstance(email_err, tuple) else email_err
            params = email_err[1] if isinstance(email_err, tuple) else None
            raise SupportDomainError(key, params=params)

    raw_phone = str(data.get("contact_phone") or "").strip()
    contact_phone = None
    if raw_phone:
        normalized = normalize_iranian_phone(raw_phone)
        if not normalized:
            raise SupportDomainError("auth.invalidIranianPhone")
        contact_phone = normalized

    return {
        "subject": subject,
        "message": message,
        "category": category,
        "priority": priority,
        "contact_email": contact_email,
        "contact_phone": contact_phone,
    }


def create_support_ticket(user: User, data: dict) -> SupportTicket:
    validated = validate_ticket_create_payload(data)
    now = datetime.now(timezone.utc)

    ticket = SupportTicket(
        user_id=user.user_id,
        subject=validated["subject"],
        category=validated["category"],
        priority=validated["priority"],
        status="open",
        contact_email=validated["contact_email"] or user.email,
        contact_phone=validated["contact_phone"] or user.phone_number,
        last_reply_at=now,
        created_at=now,
        updated_at=now,
    )
    db.session.add(ticket)
    db.session.flush()

    initial_msg = SupportTicketMessage(
        ticket_id=ticket.ticket_id,
        sender_user_id=user.user_id,
        sender_role="user",
        sender_name=_sender_display_name(user),
        body=validated["message"],
        created_at=now,
    )
    db.session.add(initial_msg)
    db.session.commit()

    record_audit_log(
        action="support.ticket.created",
        category="support",
        level="info",
        actor=user,
        target_type="support_ticket",
        target_id=ticket.ticket_id,
        message=f"Support ticket {ticket.ticket_code} created: {ticket.subject}",
        details={
            "ticket_code": ticket.ticket_code,
            "category": ticket.category,
            "priority": ticket.priority,
        },
    )
    return ticket


def add_user_ticket_reply(ticket: SupportTicket, user: User, raw_body: str | None) -> SupportTicketMessage:
    if ticket.status == "closed":
        raise SupportDomainError("support.ticketClosed")

    body = str(raw_body or "").strip()
    if not body:
        raise SupportDomainError("support.messageRequired")
    if len(body) > 4000:
        raise SupportDomainError("support.messageTooLong")

    now = datetime.now(timezone.utc)
    msg = SupportTicketMessage(
        ticket_id=ticket.ticket_id,
        sender_user_id=user.user_id,
        sender_role="user",
        sender_name=_sender_display_name(user),
        body=body,
        created_at=now,
    )
    db.session.add(msg)
    if ticket.status == "answered":
        ticket.status = "open"
    ticket.last_reply_at = now
    ticket.updated_at = now
    db.session.commit()

    record_audit_log(
        action="support.ticket.user_replied",
        category="support",
        level="info",
        actor=user,
        target_type="support_ticket",
        target_id=ticket.ticket_id,
        message=f"User replied on ticket {ticket.ticket_code}",
    )
    return msg


def add_admin_ticket_reply(
    ticket: SupportTicket,
    admin: User,
    raw_body: str | None,
    *,
    new_status: str | None = None,
) -> SupportTicketMessage:
    body = str(raw_body or "").strip()
    if not body:
        raise SupportDomainError("support.messageRequired")
    if len(body) > 4000:
        raise SupportDomainError("support.messageTooLong")

    resolved_status = (new_status or "answered").strip().lower()
    if resolved_status not in TICKET_STATUSES:
        raise SupportDomainError("support.invalidStatus")

    now = datetime.now(timezone.utc)
    msg = SupportTicketMessage(
        ticket_id=ticket.ticket_id,
        sender_user_id=admin.user_id,
        sender_role="admin",
        sender_name=_sender_display_name(admin),
        body=body,
        created_at=now,
    )
    db.session.add(msg)
    ticket.status = resolved_status
    ticket.assigned_admin_id = admin.user_id
    ticket.last_reply_at = now
    ticket.updated_at = now
    db.session.commit()

    record_audit_log(
        action="admin.ticket.replied",
        category="admin",
        level="info",
        actor=admin,
        target_type="support_ticket",
        target_id=ticket.ticket_id,
        message=f"Admin replied to {ticket.ticket_code} (status -> {resolved_status})",
        details={"ticket_code": ticket.ticket_code, "status": resolved_status},
    )
    return msg
