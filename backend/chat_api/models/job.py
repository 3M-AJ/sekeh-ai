import json
from sqlalchemy.types import TypeDecorator, Text

try:
    from pgvector.sqlalchemy import Vector as PgVector
except ImportError:  # pragma: no cover - optional in minimal test envs
    PgVector = None

from ..extensions import db, BIGINT_ID


class EmbeddingVector(TypeDecorator):
    """Uses pgvector Vector(dim) on PostgreSQL and JSON-encoded Text on SQLite."""

    impl = Text
    cache_ok = True

    def __init__(self, dim: int = 1024):
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql" and PgVector is not None:
            return dialect.type_descriptor(PgVector(self.dim))
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql" and PgVector is not None:
            return value
        if isinstance(value, str):
            return value
        return json.dumps([float(x) for x in value])

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql" and PgVector is not None:
            return value
        if isinstance(value, str):
            try:
                return json.loads(value)
            except (ValueError, TypeError):
                return value
        return value


class Job(db.Model):
    __tablename__ = "jobs"

    job_id = db.Column(BIGINT_ID, primary_key=True)
    job_url = db.Column(db.Text, unique=True, nullable=False)

    source_site = db.Column(db.Text, nullable=True)
    job_title = db.Column(db.Text, nullable=True)
    company_name = db.Column(db.Text, nullable=True)

    location = db.Column(db.Text, nullable=True)
    paycheck = db.Column(db.Text, nullable=True)
    requirements = db.Column(db.JSON, nullable=True)

    raw_text = db.Column(db.Text, nullable=False)

    embedding = db.Column(EmbeddingVector(1024), nullable=True)
