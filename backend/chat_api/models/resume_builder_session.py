from datetime import datetime, timezone
from uuid import uuid4

from chat_api.extensions import db


class ResumeBuilderSession(db.Model):
    __tablename__ = "resume_builder_sessions"

    session_id = db.Column(
        db.String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    status = db.Column(
        db.String(32),
        nullable=False,
        default="collecting",
    )

    version = db.Column(
        db.Integer,
        nullable=False,
        default=1,
    )

    raw_text = db.Column(db.Text, nullable=False, default="")
    normalized_text = db.Column(db.Text, nullable=False, default="")
    conversation_text = db.Column(db.Text, nullable=False, default="")
    conversation_summary = db.Column(db.Text, nullable=False, default="")

    structured_data = db.Column(db.JSON, nullable=False, default=dict)
    gaps = db.Column(db.JSON, nullable=False, default=dict)
    current_question = db.Column(db.JSON, nullable=True)
    qa_history = db.Column(db.JSON, nullable=False, default=list)
    messages = db.Column(db.JSON, nullable=False, default=list)
    asked_deficiencies = db.Column(db.JSON, nullable=False, default=list)
    asked_deficiency_codes = db.Column(db.JSON, nullable=False, default=list)
    suppressed_facts = db.Column(db.JSON, nullable=False, default=list)

    question_count = db.Column(db.Integer, nullable=False, default=0)

    resume_id = db.Column(
        db.Integer,
        db.ForeignKey("resumes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    expires_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    user = db.relationship(
        "User",
        backref=db.backref("resume_builder_sessions", cascade="all, delete-orphan"),
    )

    resume = db.relationship(
        "Resume",
        foreign_keys=[resume_id],
    )

    def __repr__(self) -> str:
        return f"<ResumeBuilderSession {self.session_id} user={self.user_id} status={self.status}>"
