"""
Migration 002: Email-only auth with OTP.

- Wipe all user records (and dependent rows)
- Drop users.username; require users.email
- Create email_otps
- Fix token_blocklist.user_id ON DELETE SET NULL
"""
from sqlalchemy import text


def _has_table(inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_column(inspector, table_name: str, col_name: str) -> bool:
    if not _has_table(inspector, table_name):
        return False
    return any(col["name"] == col_name for col in inspector.get_columns(table_name))


def _wipe_users(conn, inspector, is_pg: bool):
    if not _has_table(inspector, "users"):
        return

    if is_pg:
        conn.execute(text("TRUNCATE TABLE users RESTART IDENTITY CASCADE"))
        if _has_table(inspector, "token_blocklist"):
            conn.execute(text("DELETE FROM token_blocklist"))
        return

    # SQLite: disable FKs and clear known dependent tables, then users.
    conn.execute(text("PRAGMA foreign_keys=OFF"))
    dependent_tables = [
        "messages",
        "chat_workflow_contexts",
        "workflow_operations",
        "idempotency_records",
        "wallet_reservations",
        "wallet_ledger",
        "user_wallets",
        "bookmarks",
        "resumes",
        "chats",
        "token_blocklist",
        "email_otps",
        "users",
    ]
    for table in dependent_tables:
        if _has_table(inspector, table):
            conn.execute(text(f"DELETE FROM {table}"))
    conn.execute(text("PRAGMA foreign_keys=ON"))


def _rebuild_users_sqlite(conn, inspector):
    """Recreate users without username and with email NOT NULL (empty after wipe)."""
    conn.execute(text("PRAGMA foreign_keys=OFF"))
    conn.execute(text("DROP TABLE IF EXISTS users_new"))
    conn.execute(
        text(
            """
            CREATE TABLE users_new (
                user_id INTEGER PRIMARY KEY,
                email VARCHAR(255) NOT NULL,
                phone_number VARCHAR(20),
                password_hash VARCHAR(255) NOT NULL,
                role VARCHAR(20) NOT NULL DEFAULT 'user',
                created_at TIMESTAMP NOT NULL,
                updated_at TIMESTAMP NOT NULL
            )
            """
        )
    )
    conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users_new (email)"))
    conn.execute(
        text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_phone_number ON users_new (phone_number)")
    )
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_role ON users_new (role)"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_created_at ON users_new (created_at)"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_updated_at ON users_new (updated_at)"))
    conn.execute(text("DROP TABLE IF EXISTS users"))
    conn.execute(text("ALTER TABLE users_new RENAME TO users"))
    conn.execute(text("PRAGMA foreign_keys=ON"))


def _fix_token_blocklist_fk(conn, inspector, is_pg: bool):
    if not _has_table(inspector, "token_blocklist"):
        return

    if is_pg:
        # Drop existing FK(s) on user_id and recreate with ON DELETE SET NULL
        rows = conn.execute(
            text(
                """
                SELECT tc.constraint_name
                FROM information_schema.table_constraints tc
                JOIN information_schema.key_column_usage kcu
                  ON tc.constraint_name = kcu.constraint_name
                 AND tc.table_schema = kcu.table_schema
                WHERE tc.table_name = 'token_blocklist'
                  AND tc.constraint_type = 'FOREIGN KEY'
                  AND kcu.column_name = 'user_id'
                """
            )
        ).fetchall()
        for (constraint_name,) in rows:
            conn.execute(
                text(
                    f'ALTER TABLE token_blocklist DROP CONSTRAINT IF EXISTS "{constraint_name}"'
                )
            )
        conn.execute(
            text(
                """
                ALTER TABLE token_blocklist
                ADD CONSTRAINT token_blocklist_user_id_fkey
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
                """
            )
        )
        return

    # SQLite: rebuild token_blocklist with ON DELETE SET NULL
    conn.execute(text("PRAGMA foreign_keys=OFF"))
    conn.execute(text("DROP TABLE IF EXISTS token_blocklist_new"))
    conn.execute(
        text(
            """
            CREATE TABLE token_blocklist_new (
                id INTEGER PRIMARY KEY,
                jti VARCHAR(36) NOT NULL,
                token_type VARCHAR(10) NOT NULL,
                user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
                revoked_at TIMESTAMP NOT NULL
            )
            """
        )
    )
    if _has_table(inspector, "token_blocklist"):
        conn.execute(
            text(
                """
                INSERT INTO token_blocklist_new (id, jti, token_type, user_id, revoked_at)
                SELECT id, jti, token_type, user_id, revoked_at FROM token_blocklist
                """
            )
        )
    conn.execute(text("DROP TABLE IF EXISTS token_blocklist"))
    conn.execute(text("ALTER TABLE token_blocklist_new RENAME TO token_blocklist"))
    conn.execute(
        text("CREATE UNIQUE INDEX IF NOT EXISTS ix_token_blocklist_jti ON token_blocklist (jti)")
    )
    conn.execute(text("PRAGMA foreign_keys=ON"))


def upgrade(conn, inspector, dialect_name: str):
    is_pg = dialect_name == "postgresql"
    id_type = "BIGSERIAL" if is_pg else "INTEGER"
    ts_type = "TIMESTAMPTZ" if is_pg else "TIMESTAMP"

    # Refresh inspector after potential prior migrations in same process
    from sqlalchemy import inspect as sa_inspect

    # 1. Wipe all user data
    _wipe_users(conn, inspector, is_pg)

    # 2. Reshape users table
    if is_pg and _has_table(inspector, "users"):
        if _has_column(inspector, "users", "username"):
            conn.execute(text("ALTER TABLE users DROP COLUMN IF EXISTS username"))
        if not _has_column(inspector, "users", "email"):
            conn.execute(text("ALTER TABLE users ADD COLUMN email VARCHAR(255)"))
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users (email)"
                )
            )
        # After wipe, safe to require email
        conn.execute(text("ALTER TABLE users ALTER COLUMN email SET NOT NULL"))
    elif _has_table(inspector, "users"):
        # SQLite: rebuild for clean constraints
        _rebuild_users_sqlite(conn, inspector)
    elif not _has_table(inspector, "users"):
        # Extremely empty DB — create minimal users shape (create_all usually handles this)
        if is_pg:
            conn.execute(
                text(
                    f"""
                    CREATE TABLE users (
                        user_id SERIAL PRIMARY KEY,
                        email VARCHAR(255) NOT NULL UNIQUE,
                        phone_number VARCHAR(20) UNIQUE,
                        password_hash VARCHAR(255) NOT NULL,
                        role VARCHAR(20) NOT NULL DEFAULT 'user',
                        created_at {ts_type} NOT NULL,
                        updated_at {ts_type} NOT NULL
                    )
                    """
                )
            )
        else:
            _rebuild_users_sqlite(conn, inspector)

    # 3. Create email_otps
    conn.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS email_otps (
                id {id_type} PRIMARY KEY,
                email VARCHAR(255) NOT NULL,
                purpose VARCHAR(32) NOT NULL,
                code_hash VARCHAR(255) NOT NULL,
                expires_at {ts_type} NOT NULL,
                consumed_at {ts_type},
                attempt_count INTEGER NOT NULL DEFAULT 0,
                last_sent_at {ts_type} NOT NULL,
                created_at {ts_type} NOT NULL
            )
            """
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_email_otps_email_purpose ON email_otps (email, purpose)"
        )
    )
    conn.execute(
        text("CREATE INDEX IF NOT EXISTS ix_email_otps_expires_at ON email_otps (expires_at)")
    )

    # 4. Fix token_blocklist FK
    # Re-inspect so SQLite rebuild of users is visible
    bind = conn
    try:
        fresh = sa_inspect(bind)
    except Exception:
        fresh = inspector
    _fix_token_blocklist_fk(conn, fresh, is_pg)
