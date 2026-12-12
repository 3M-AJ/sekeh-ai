"""
Migration 004: Create `phone_otp_codes` table for Iranian phone OTP login.

Idempotent and dialect-aware (PostgreSQL and SQLite).
"""
from sqlalchemy import text


def _has_table(inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def upgrade(conn, inspector, dialect_name: str):
    if _has_table(inspector, "phone_otp_codes"):
        return

    is_pg = dialect_name == "postgresql"
    id_col = "BIGSERIAL PRIMARY KEY" if is_pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
    ts_type = "TIMESTAMPTZ" if is_pg else "TIMESTAMP"

    conn.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS phone_otp_codes (
                id {id_col},
                phone_number VARCHAR(20) NOT NULL,
                code_hash VARCHAR(64) NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                max_attempts INTEGER NOT NULL DEFAULT 5,
                created_at {ts_type} NOT NULL,
                expires_at {ts_type} NOT NULL,
                consumed_at {ts_type}
            )
            """
        )
    )

    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_phone_otp_codes_phone_number "
            "ON phone_otp_codes (phone_number)"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_phone_otp_codes_created_at "
            "ON phone_otp_codes (created_at)"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_phone_otp_codes_expires_at "
            "ON phone_otp_codes (expires_at)"
        )
    )
