"""
Migration 006: Create `system_logs`, `support_tickets`, and `support_ticket_messages`
tables, and promote bootstrap admin phone `09304339483` if already registered.

Idempotent and dialect-aware (PostgreSQL and SQLite).
"""
from sqlalchemy import text


def _has_table(inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def upgrade(conn, inspector, dialect_name: str):
    is_pg = dialect_name == "postgresql"
    id_col = "BIGSERIAL PRIMARY KEY" if is_pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
    ts_type = "TIMESTAMPTZ" if is_pg else "TIMESTAMP"
    json_type = "JSONB" if is_pg else "TEXT"

    if not _has_table(inspector, "system_logs"):
        conn.execute(
            text(
                f"""
                CREATE TABLE IF NOT EXISTS system_logs (
                    log_id {id_col},
                    created_at {ts_type} NOT NULL,
                    level VARCHAR(16) NOT NULL DEFAULT 'info',
                    category VARCHAR(32) NOT NULL DEFAULT 'system',
                    action VARCHAR(128) NOT NULL,
                    actor_user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
                    actor_username VARCHAR(255),
                    actor_role VARCHAR(20),
                    target_type VARCHAR(64),
                    target_id VARCHAR(64),
                    http_method VARCHAR(10),
                    path VARCHAR(512),
                    query_string VARCHAR(512),
                    status_code INTEGER,
                    duration_ms INTEGER,
                    ip_address VARCHAR(64),
                    user_agent VARCHAR(512),
                    request_id VARCHAR(64),
                    error_key VARCHAR(128),
                    message TEXT,
                    details_json {json_type}
                )
                """
            )
        )

        for col in (
            "created_at",
            "level",
            "category",
            "action",
            "actor_user_id",
            "target_type",
            "target_id",
            "http_method",
            "path",
            "status_code",
            "ip_address",
            "request_id",
            "error_key",
        ):
            conn.execute(
                text(
                    f"CREATE INDEX IF NOT EXISTS ix_system_logs_{col} "
                    f"ON system_logs ({col})"
                )
            )

    if not _has_table(inspector, "support_tickets"):
        conn.execute(
            text(
                f"""
                CREATE TABLE IF NOT EXISTS support_tickets (
                    ticket_id {id_col},
                    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    subject VARCHAR(200) NOT NULL,
                    category VARCHAR(32) NOT NULL DEFAULT 'general',
                    priority VARCHAR(16) NOT NULL DEFAULT 'normal',
                    status VARCHAR(24) NOT NULL DEFAULT 'open',
                    contact_email VARCHAR(255),
                    contact_phone VARCHAR(20),
                    admin_note TEXT,
                    assigned_admin_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
                    last_reply_at {ts_type},
                    created_at {ts_type} NOT NULL,
                    updated_at {ts_type} NOT NULL
                )
                """
            )
        )

        for col in (
            "user_id",
            "category",
            "priority",
            "status",
            "assigned_admin_id",
            "last_reply_at",
            "created_at",
            "updated_at",
        ):
            conn.execute(
                text(
                    f"CREATE INDEX IF NOT EXISTS ix_support_tickets_{col} "
                    f"ON support_tickets ({col})"
                )
            )

    if not _has_table(inspector, "support_ticket_messages"):
        conn.execute(
            text(
                f"""
                CREATE TABLE IF NOT EXISTS support_ticket_messages (
                    message_id {id_col},
                    ticket_id BIGINT NOT NULL REFERENCES support_tickets(ticket_id) ON DELETE CASCADE,
                    sender_user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
                    sender_role VARCHAR(20) NOT NULL DEFAULT 'user',
                    sender_name VARCHAR(255),
                    body TEXT NOT NULL,
                    created_at {ts_type} NOT NULL
                )
                """
            )
        )

        for col in ("ticket_id", "sender_user_id", "created_at"):
            conn.execute(
                text(
                    f"CREATE INDEX IF NOT EXISTS ix_support_ticket_messages_{col} "
                    f"ON support_ticket_messages ({col})"
                )
            )

    if _has_table(inspector, "users"):
        conn.execute(
            text(
                "UPDATE users SET role = 'admin', phone_number = '09304339483' "
                "WHERE phone_number IN ('09304339483', '+989304339483', '989304339483')"
            )
        )
