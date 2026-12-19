from datetime import datetime, timezone
from ..extensions import db


class User(db.Model):
    __tablename__ = "users"

    user_id = db.Column(db.Integer, primary_key=True)

    google_id = db.Column(
        db.String(255),
        unique=True,
        nullable=True,
        index=True,
    )

    username = db.Column(
        db.String(255),
        unique=True,
        nullable=False,
        index=True,
    )

    email = db.Column(
        db.String(255),
        unique=True,
        nullable=True,
        index=True,
    )

    full_name = db.Column(
        db.String(255),
        nullable=True,
    )

    avatar_url = db.Column(
        db.String(512),
        nullable=True,
    )

    phone_number = db.Column(
        db.String(20),
        unique=True,
        nullable=True,
        index=True,
    )

    auth_provider = db.Column(
        db.String(32),
        nullable=False,
        default="google",
    )

    password_hash = db.Column(
        db.String(255),
        nullable=True,
    )

    role = db.Column(
        db.String(20),
        nullable=False,
        default="user",
        index=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )

    chats = db.relationship(
        "Chat",
        back_populates="user",
        cascade="all, delete-orphan"
    )

    wallet = db.relationship(
        "UserWallet",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    wallet_reservations = db.relationship(
        "WalletReservation",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    wallet_ledger = db.relationship(
        "WalletLedger",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    idempotency_records = db.relationship(
        "IdempotencyRecord",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    workflow_operations = db.relationship(
        "WorkflowOperation",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    support_tickets = db.relationship(
        "SupportTicket",
        foreign_keys="SupportTicket.user_id",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(self):
        return {
            "user_id": self.user_id,
            "username": self.username,
            "email": self.email,
            "full_name": self.full_name,
            "avatar_url": self.avatar_url,
            "phone_number": self.phone_number,
            "auth_provider": self.auth_provider or "google",
            "role": self.role,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
