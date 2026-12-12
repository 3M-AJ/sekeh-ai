"""
Migration 003: Create `resume_builder_sessions` table for structured Resume Builder sessions.

Idempotent and dialect-aware (PostgreSQL and SQLite).
"""
from sqlalchemy import text


def _has_table(inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def upgrade(conn, inspector, dialect_name: str):
    if _has_table(inspector, "resume_builder_sessions"):
        return

    is_pg = dialect_name == "postgresql"
    json_type = "JSONB" if is_pg else "JSON"
    ts_type = "TIMESTAMPTZ" if is_pg else "TIMESTAMP"

    conn.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS resume_builder_sessions (
                session_id VARCHAR(36) PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                status VARCHAR(32) NOT NULL DEFAULT 'collecting',
                version INTEGER NOT NULL DEFAULT 1,
                raw_text TEXT NOT NULL DEFAULT '',
                normalized_text TEXT NOT NULL DEFAULT '',
                conversation_text TEXT NOT NULL DEFAULT '',
                conversation_summary TEXT NOT NULL DEFAULT '',
                structured_data {json_type} NOT NULL,
                gaps {json_type} NOT NULL,
                current_question {json_type},
                qa_history {json_type} NOT NULL,
                messages {json_type} NOT NULL,
                asked_deficiencies {json_type} NOT NULL,
                asked_deficiency_codes {json_type} NOT NULL,
                suppressed_facts {json_type} NOT NULL,
                question_count INTEGER NOT NULL DEFAULT 0,
                resume_id INTEGER REFERENCES resumes(id) ON DELETE SET NULL,
                created_at {ts_type} NOT NULL,
                updated_at {ts_type} NOT NULL,
                expires_at {ts_type} NOT NULL
            )
            """
        )
    )

    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_resume_builder_sessions_user_id "
            "ON resume_builder_sessions (user_id)"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_resume_builder_sessions_resume_id "
            "ON resume_builder_sessions (resume_id)"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_resume_builder_sessions_expires_at "
            "ON resume_builder_sessions (expires_at)"
        )
    )
