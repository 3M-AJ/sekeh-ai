"""
Migration 002: Switch authentication to Google OAuth (Gmail login only).

Safely and idempotently brings any existing `users` table (PostgreSQL or SQLite)
into full alignment with the `User` model:
  - Ensures `google_id`, `username`, `email`, `full_name`, `avatar_url`,
    `phone_number`, `auth_provider`, `password_hash` (nullable), `role`,
    `created_at`, and `updated_at` all exist.
  - Backfills `username` for any existing rows if the column was missing.
  - Drops NOT NULL on `password_hash` so Google-authenticated users need no password.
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

    is_pg = dialect_name == "postgresql"
    ts_type = "TIMESTAMPTZ" if is_pg else "TIMESTAMP"
    ts_default = "NOW()" if is_pg else "CURRENT_TIMESTAMP"
    cols = _get_columns(inspector, "users")

    # 1. google_id
    if "google_id" not in cols:
        conn.execute(text("ALTER TABLE users ADD COLUMN google_id VARCHAR(255)"))
    conn.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_google_id ON users (google_id)"
        )
    )

    # 2. email
    if "email" not in cols:
        conn.execute(text("ALTER TABLE users ADD COLUMN email VARCHAR(255)"))
    conn.execute(
        text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users (email)")
    )

    # 3. username (add nullable -> backfill existing rows -> enforce NOT NULL + unique index)
    if "username" not in cols:
        conn.execute(text("ALTER TABLE users ADD COLUMN username VARCHAR(255)"))
        if is_pg:
            conn.execute(
                text(
                    """
                    UPDATE users
                    SET username = COALESCE(
                        NULLIF(
                            regexp_replace(
                                lower(split_part(COALESCE(email, ''), '@', 1)),
                                '[^a-z0-9._-]+', '_', 'g'
                            ),
                            ''
                        ),
                        'user'
                    ) || '_' || user_id::text
                    WHERE username IS NULL OR username = ''
                    """
                )
            )
            conn.execute(text("ALTER TABLE users ALTER COLUMN username SET NOT NULL"))
        else:
            conn.execute(
                text(
                    "UPDATE users SET username = 'user_' || user_id WHERE username IS NULL OR username = ''"
                )
            )
    conn.execute(
        text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_username ON users (username)")
    )

    # 4. full_name
    if "full_name" not in cols:
        conn.execute(text("ALTER TABLE users ADD COLUMN full_name VARCHAR(255)"))

    # 5. avatar_url
    if "avatar_url" not in cols:
        conn.execute(text("ALTER TABLE users ADD COLUMN avatar_url VARCHAR(512)"))

    # 6. phone_number
    if "phone_number" not in cols:
        conn.execute(text("ALTER TABLE users ADD COLUMN phone_number VARCHAR(20)"))
    conn.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_phone_number ON users (phone_number)"
        )
    )

    # 7. auth_provider
    if "auth_provider" not in cols:
        conn.execute(
            text(
                "ALTER TABLE users ADD COLUMN auth_provider VARCHAR(32) NOT NULL DEFAULT 'google'"
            )
        )
        conn.execute(
            text(
                "UPDATE users SET auth_provider = 'google' WHERE auth_provider IS NULL"
            )
        )

    # 8. role
    if "role" not in cols:
        conn.execute(
            text("ALTER TABLE users ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'user'")
        )
        conn.execute(text("UPDATE users SET role = 'user' WHERE role IS NULL"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_role ON users (role)"))

    # 9. created_at / updated_at
    if "created_at" not in cols:
        if is_pg:
            conn.execute(
                text(
                    f"ALTER TABLE users ADD COLUMN created_at {ts_type} NOT NULL DEFAULT {ts_default}"
                )
            )
        else:
            conn.execute(text(f"ALTER TABLE users ADD COLUMN created_at {ts_type}"))
            conn.execute(
                text(
                    "UPDATE users SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL"
                )
            )
    if "updated_at" not in cols:
        if is_pg:
            conn.execute(
                text(
                    f"ALTER TABLE users ADD COLUMN updated_at {ts_type} NOT NULL DEFAULT {ts_default}"
                )
            )
        else:
            conn.execute(text(f"ALTER TABLE users ADD COLUMN updated_at {ts_type}"))
            conn.execute(
                text(
                    "UPDATE users SET updated_at = CURRENT_TIMESTAMP WHERE updated_at IS NULL"
                )
            )

    # 10. password_hash (add as nullable if missing; otherwise drop NOT NULL)
    pw_col = cols.get("password_hash")
    if pw_col is None:
        conn.execute(text("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255)"))
    elif not pw_col.get("nullable", True):
        if is_pg:
            conn.execute(
                text("ALTER TABLE users ALTER COLUMN password_hash DROP NOT NULL")
            )
        else:
            # SQLite cannot ALTER COLUMN DROP NOT NULL in place; rebuild users table safely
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
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_google_id ON users (google_id)"
                )
            )
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_username ON users (username)"
                )
            )
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users (email)"
                )
            )
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_phone_number ON users (phone_number)"
                )
            )
            conn.execute(text("PRAGMA foreign_keys=ON"))
