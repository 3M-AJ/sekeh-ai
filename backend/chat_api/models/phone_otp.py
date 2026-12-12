from datetime import datetime, timezone

from ..extensions import BIGINT_ID, db


class PhoneOtpCode(db.Model):
    """Hashed one-time verification codes issued for Iranian phone authentication."""

    __tablename__ = "phone_otp_codes"

    id = db.Column(BIGINT_ID, primary_key=True, autoincrement=True)
    phone_number = db.Column(db.String(20), nullable=False, index=True)
    code_hash = db.Column(db.String(64), nullable=False)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    max_attempts = db.Column(db.Integer, nullable=False, default=5)
    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    expires_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    consumed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    def __repr__(self) -> str:
        return f"<PhoneOtpCode id={self.id} phone={self.phone_number}>"
