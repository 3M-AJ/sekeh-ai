"""
Migration 006: Add cached embedding columns on `resumes` for job explore matching.

Adds nullable `embedding` and `embedding_content_hash` columns on `resumes`.
Idempotent and dialect-aware (PostgreSQL with pgvector and SQLite).
"""
from sqlalchemy import text


def _has_table(inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_column(inspector, table_name: str, col_name: str) -> bool:
    if not _has_table(inspector, table_name):
        return False
    return any(col["name"] == col_name for col in inspector.get_columns(table_name))


def upgrade(conn, inspector, dialect_name: str):
    if not _has_table(inspector, "resumes"):
        return

    is_pg = dialect_name == "postgresql"
    if is_pg:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

    if not _has_column(inspector, "resumes", "embedding"):
        emb_type = "VECTOR(1024)" if is_pg else "TEXT"
        conn.execute(text(f"ALTER TABLE resumes ADD COLUMN embedding {emb_type}"))

    if not _has_column(inspector, "resumes", "embedding_content_hash"):
        conn.execute(
            text("ALTER TABLE resumes ADD COLUMN embedding_content_hash VARCHAR(64)")
        )
