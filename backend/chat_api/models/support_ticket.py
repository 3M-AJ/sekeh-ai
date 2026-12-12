from datetime import datetime, timezone
from ..extensions import db, BIGINT_ID


TICKET_STATUSES = ("open", "in_progress", "answered", "closed")
TICKET_PRIORITIES = ("low", "normal", "high", "urgent")
TICKET_CATEGORIES = (
    "general",
    "technical",
    "billing",
    "account",
    "bug",
    "suggestion",
)


class SupportTicket(db.Model):
    """User support ticket submitted from Contact Us and managed by admins."""

    __tablename__ = "support_tickets"

    ticket_id = db.Column(BIGINT_ID, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    subject = db.Column(db.String(200), nullable=False)

    category = db.Column(
        db.String(32),
        nullable=False,
        default="general",
        index=True,
    )

    priority = db.Column(
        db.String(16),
        nullable=False,
        default="normal",
        index=True,
    )

    status = db.Column(
        db.String(24),
        nullable=False,
        default="open",
        index=True,
    )

    contact_email = db.Column(db.String(255), nullable=True)
    contact_phone = db.Column(db.String(20), nullable=True)
    admin_note = db.Column(db.Text, nullable=True)

    assigned_admin_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    last_reply_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
        index=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    user = db.relationship(
        "User",
        foreign_keys=[user_id],
        back_populates="support_tickets",
    )

    assigned_admin = db.relationship(
        "User",
        foreign_keys=[assigned_admin_id],
    )

    messages = db.relationship(
        "SupportTicketMessage",
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="(SupportTicketMessage.created_at, SupportTicketMessage.message_id)",
    )

    @property
    def ticket_code(self) -> str | None:
        if self.ticket_id is None:
            return None
        return f"TKT-{int(self.ticket_id):05d}"

    def to_dict(
        self,
        include_messages: bool = False,
        include_admin_fields: bool = False,
    ):
        user_summary = None
        if self.user is not None:
            user_summary = {
                "user_id": self.user.user_id,
                "username": self.user.username,
                "full_name": self.user.full_name,
                "phone_number": self.user.phone_number,
                "email": self.user.email,
            }

        data = {
            "ticket_id": self.ticket_id,
            "ticket_code": self.ticket_code,
            "user_id": self.user_id,
            "user": user_summary,
            "subject": self.subject,
            "category": self.category,
            "priority": self.priority,
            "status": self.status,
            "contact_email": self.contact_email,
            "contact_phone": self.contact_phone,
            "assigned_admin_id": self.assigned_admin_id,
            "messages_count": len(self.messages) if self.messages is not None else 0,
            "last_reply_at": self.last_reply_at.isoformat() if self.last_reply_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_admin_fields:
            data["admin_note"] = self.admin_note
        if include_messages:
            data["messages"] = [m.to_dict() for m in self.messages]
        return data


class SupportTicketMessage(db.Model):
    """Conversation message inside a support ticket."""

    __tablename__ = "support_ticket_messages"

    message_id = db.Column(BIGINT_ID, primary_key=True)

    ticket_id = db.Column(
        BIGINT_ID,
        db.ForeignKey("support_tickets.ticket_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    sender_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    sender_role = db.Column(
        db.String(20),
        nullable=False,
        default="user",
    )  # user | admin

    sender_name = db.Column(db.String(255), nullable=True)
    body = db.Column(db.Text, nullable=False)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    ticket = db.relationship("SupportTicket", back_populates="messages")

    def to_dict(self):
        return {
            "message_id": self.message_id,
            "ticket_id": self.ticket_id,
            "sender_user_id": self.sender_user_id,
            "sender_role": self.sender_role,
            "sender_name": self.sender_name,
            "body": self.body,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
