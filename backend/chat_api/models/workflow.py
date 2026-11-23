from datetime import datetime, timezone
from ..extensions import db, BIGINT_ID


class ChatWorkflowContext(db.Model):
    """Per-chat workflow draft selections, immutable execution snapshots, and mode state."""

    __tablename__ = "chat_workflow_contexts"

    chat_id = db.Column(
        BIGINT_ID,
        db.ForeignKey("chats.chat_id", ondelete="CASCADE"),
        primary_key=True,
    )

    selected_resume_id = db.Column(
        db.Integer,
        db.ForeignKey("resumes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    selected_job_id = db.Column(
        BIGINT_ID,
        db.ForeignKey("jobs.job_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Provenance metadata only: intentionally NOT a cascading FK so deleting
    # the source search chat never deletes or breaks the interview chat.
    source_search_chat_id = db.Column(
        BIGINT_ID,
        nullable=True,
        index=True,
    )

    job_source = db.Column(
        db.String(20),
        nullable=True,  # "catalog" | "manual"
    )

    snapshot_json = db.Column(db.JSON, nullable=True)
    resume_builder_state_json = db.Column(db.JSON, nullable=True)
    interview_state_json = db.Column(db.JSON, nullable=True)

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

    chat = db.relationship("Chat", back_populates="workflow_context")


class WorkflowOperation(db.Model):
    """Tracks per-turn / per-search operation lifecycle for recovery and concurrency control."""

    __tablename__ = "workflow_operations"

    operation_id = db.Column(BIGINT_ID, primary_key=True)

    chat_id = db.Column(
        BIGINT_ID,
        db.ForeignKey("chats.chat_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    mode = db.Column(db.String(32), nullable=False)
    action = db.Column(db.String(32), nullable=False)
    idempotency_key = db.Column(db.String(128), nullable=True, index=True)

    status = db.Column(
        db.String(24),
        nullable=False,
        default="processing",
        index=True,
    )  # processing | succeeded | failed

    error_code = db.Column(db.String(64), nullable=True)
    error_message = db.Column(db.String(500), nullable=True)

    result_message_id = db.Column(BIGINT_ID, nullable=True)
    result_payload_json = db.Column(db.JSON, nullable=True)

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
    )

    finished_at = db.Column(db.DateTime(timezone=True), nullable=True)

    chat = db.relationship("Chat", back_populates="operations")

    def to_dict(self):
        return {
            "operation_id": self.operation_id,
            "chat_id": self.chat_id,
            "mode": self.mode,
            "action": self.action,
            "status": self.status,
            "error_code": self.error_code,
            "error_message": self.error_message,
            "result_message_id": self.result_message_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
        }


class IdempotencyRecord(db.Model):
    """User- and scope-bound idempotency key store with payload fingerprinting."""

    __tablename__ = "idempotency_records"

    id = db.Column(BIGINT_ID, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    scope = db.Column(db.String(64), nullable=False)
    scope_target = db.Column(db.String(64), nullable=False, default="global")
    idempotency_key = db.Column(db.String(128), nullable=False)
    request_hash = db.Column(db.String(64), nullable=False)

    status = db.Column(
        db.String(24),
        nullable=False,
        default="in_progress",
        index=True,
    )  # in_progress | succeeded | failed

    http_status = db.Column(db.Integer, nullable=True)
    response_json = db.Column(db.JSON, nullable=True)
    operation_id = db.Column(BIGINT_ID, nullable=True)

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

    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "scope",
            "scope_target",
            "idempotency_key",
            name="uq_idempotency_user_scope_key",
        ),
    )
