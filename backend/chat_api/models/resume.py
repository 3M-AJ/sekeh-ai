from datetime import datetime, timezone
from chat_api.extensions import db
from chat_api.models.job import EmbeddingVector


class Resume(db.Model):
    __tablename__ = "resumes"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    title = db.Column(db.String(120), nullable=False)
    content = db.Column(db.Text, nullable=False)
    embedding = db.Column(EmbeddingVector(1024), nullable=True)
    embedding_content_hash = db.Column(db.String(64), nullable=True)

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    user = db.relationship(
        "User",
        backref=db.backref("resumes", cascade="all, delete-orphan"),
    )

    def __repr__(self):
        return f"<Resume {self.id} - {self.title}>"
