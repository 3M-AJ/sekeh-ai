from datetime import datetime, timezone
from ..extensions import db, BIGINT_ID


class SystemLog(db.Model):
    """Structured audit and HTTP request/error log for the admin panel."""

    __tablename__ = "system_logs"

    log_id = db.Column(BIGINT_ID, primary_key=True)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    level = db.Column(
        db.String(16),
        nullable=False,
        default="info",
        index=True,
    )  # info | warning | error | critical

    category = db.Column(
        db.String(32),
        nullable=False,
        default="system",
        index=True,
    )  # http | auth | admin | chat | billing | resume | job | support | system

    action = db.Column(
        db.String(128),
        nullable=False,
        index=True,
    )

    actor_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    actor_username = db.Column(db.String(255), nullable=True)
    actor_role = db.Column(db.String(20), nullable=True)

    target_type = db.Column(db.String(64), nullable=True, index=True)
    target_id = db.Column(db.String(64), nullable=True, index=True)

    http_method = db.Column(db.String(10), nullable=True, index=True)
    path = db.Column(db.String(512), nullable=True, index=True)
    query_string = db.Column(db.String(512), nullable=True)
    status_code = db.Column(db.Integer, nullable=True, index=True)
    duration_ms = db.Column(db.Integer, nullable=True)

    ip_address = db.Column(db.String(64), nullable=True, index=True)
    user_agent = db.Column(db.String(512), nullable=True)
    request_id = db.Column(db.String(64), nullable=True, index=True)
    error_key = db.Column(db.String(128), nullable=True, index=True)

    message = db.Column(db.Text, nullable=True)
    details_json = db.Column(db.JSON, nullable=True)

    def to_dict(self, include_details: bool = True):
        data = {
            "log_id": self.log_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "level": self.level,
            "category": self.category,
            "action": self.action,
            "actor_user_id": self.actor_user_id,
            "actor_username": self.actor_username,
            "actor_role": self.actor_role,
            "target_type": self.target_type,
            "target_id": self.target_id,
            "http_method": self.http_method,
            "path": self.path,
            "query_string": self.query_string,
            "status_code": self.status_code,
            "duration_ms": self.duration_ms,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "request_id": self.request_id,
            "error_key": self.error_key,
            "message": self.message,
        }
        if include_details:
            data["details"] = self.details_json
        return data
