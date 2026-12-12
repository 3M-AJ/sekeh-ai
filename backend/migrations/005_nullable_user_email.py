"""
Migration 005: Ensure `users.email` is nullable for phone-OTP-only users.

Legacy schemas created `users.email` as `NOT NULL`. Users signing up via
Iranian mobile phone OTP do not provide an email address on initial login.
Idempotent and dialect-aware (PostgreSQL and SQLite).
"""
from sqlalchemy import text


def _has_table(inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _get_columns(inspector, table_name: str) -> dict[str, dict]:
    if not _has_table(inspector, table_name):
        return {}
    return {col["name"]: col for col in inspector.get_columns(table_name)}


def upgrade(conn, inspector, dialect_name: str):
    if not _has_table(inspector, "users"):
        return

    cols = _get_columns(inspector, "users")
    email_col = cols.get("email")
    if email_col is None or email_col.get("nullable", True):
        return

    if dialect_name == "postgresql":
        conn.execute(text("ALTER TABLE users ALTER COLUMN email DROP NOT NULL"))
        return

    # SQLite cannot ALTER COLUMN DROP NOT NULL in place; rebuild users safely.
    conn.execute(text("PRAGMA foreign_keys=OFF"))
    conn.execute(
        text(
            """
            CREATE TABLE users_new (
                user_id INTEGER PRIMARY KEY,
                google_id VARCHAR(255),
                username VARCHAR(255) NOT NULL UNIQUE,
                email VARCHAR(255) UNIQUE,
                full_name VARCHAR(255),
                avatar_url VARCHAR(512),
                phone_number VARCHAR(20) UNIQUE,
                auth_provider VARCHAR(32) NOT NULL DEFAULT 'google',
                password_hash VARCHAR(255),
                role VARCHAR(20) NOT NULL DEFAULT 'user',
                created_at TIMESTAMP NOT NULL,
                updated_at TIMESTAMP NOT NULL
            )
            """
        )
    )
    conn.execute(
        text(
            """
            INSERT INTO users_new (
                user_id, google_id, username, email, full_name, avatar_url,
                phone_number, auth_provider, password_hash, role, created_at, updated_at
            )
            SELECT
                user_id, google_id, username, email, full_name, avatar_url,
                phone_number, auth_provider, password_hash, role, created_at, updated_at
            FROM users
            """
        )
    )
    conn.execute(text("DROP TABLE users"))
    conn.execute(text("ALTER TABLE users_new RENAME TO users"))
    conn.execute(
        text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_google_id ON users (google_id)")
    )
    conn.execute(
        text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_username ON users (username)")
    )
    conn.execute(
        text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users (email)")
    )
    conn.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_phone_number ON users (phone_number)"
        )
    )
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_role ON users (role)"))
    conn.execute(
        text("CREATE INDEX IF NOT EXISTS ix_users_created_at ON users (created_at)")
    )
    conn.execute(
        text("CREATE INDEX IF NOT EXISTS ix_users_updated_at ON users (updated_at)")
    )
    conn.execute(text("PRAGMA foreign_keys=ON"))
