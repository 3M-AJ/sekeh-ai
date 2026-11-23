from datetime import datetime, timezone
from ..extensions import db, BIGINT_ID


class UserWallet(db.Model):
    """Minimal authoritative coin balance per user (no public crediting API)."""

    __tablename__ = "user_wallets"

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="CASCADE"),
        primary_key=True,
    )

    balance = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    version = db.Column(
        db.Integer,
        nullable=False,
        default=1,
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        db.CheckConstraint("balance >= 0", name="ck_user_wallet_balance_non_negative"),
    )


class WalletReservation(db.Model):
    """Atomic coin reservation with expiry and state-checked capture/release."""

    __tablename__ = "wallet_reservations"

    reservation_id = db.Column(BIGINT_ID, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    chat_id = db.Column(
        BIGINT_ID,
        db.ForeignKey("chats.chat_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    operation_id = db.Column(
        BIGINT_ID,
        nullable=True,
        index=True,
    )

    idempotency_key = db.Column(db.String(128), nullable=False)
    amount = db.Column(db.Integer, nullable=False)

    status = db.Column(
        db.String(24),
        nullable=False,
        default="reserved",
        index=True,
    )  # reserved | captured | released | expired

    expires_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    finalized_at = db.Column(db.DateTime(timezone=True), nullable=True)

    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "idempotency_key",
            name="uq_wallet_reservation_user_key",
        ),
        db.CheckConstraint("amount > 0", name="ck_wallet_reservation_positive"),
    )


class WalletLedger(db.Model):
    """Immutable audit log of all coin balance transitions."""

    __tablename__ = "wallet_ledger"

    ledger_id = db.Column(BIGINT_ID, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    reservation_id = db.Column(
        BIGINT_ID,
        db.ForeignKey("wallet_reservations.reservation_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    event_type = db.Column(
        db.String(32),
        nullable=False,
        index=True,
    )  # reserve | capture | release | expire | credit

    amount_delta = db.Column(db.Integer, nullable=False)
    balance_after = db.Column(db.Integer, nullable=False)
    metadata_json = db.Column(db.JSON, nullable=True)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
