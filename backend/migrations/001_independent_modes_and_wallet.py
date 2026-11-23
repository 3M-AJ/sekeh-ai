"""
Migration 001: Independent modes (resume_builder, job_search, interview),
draft/workflow context, operation tracking, idempotency records, and coin wallet ledger.

Safe and repeatable on both empty and pre-existing databases (PostgreSQL and SQLite).
Backfills existing chats to mode='general', workflow_status='active', draft_version=1.
"""
from sqlalchemy import text


def _has_table(inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_column(inspector, table_name: str, col_name: str) -> bool:
    if not _has_table(inspector, table_name):
        return False
    return any(col["name"] == col_name for col in inspector.get_columns(table_name))


def upgrade(conn, inspector, dialect_name: str):
    is_pg = dialect_name == "postgresql"
    id_type = "BIGSERIAL" if is_pg else "INTEGER"
    bigint_type = "BIGINT" if is_pg else "INTEGER"
    json_type = "JSONB" if is_pg else "TEXT"
    ts_type = "TIMESTAMPTZ" if is_pg else "TIMESTAMP"

    # 1. Extend existing `chats` table safely and backfill legacy chats
    if _has_table(inspector, "chats"):
        if not _has_column(inspector, "chats", "mode"):
            conn.execute(
                text("ALTER TABLE chats ADD COLUMN mode VARCHAR(32) NOT NULL DEFAULT 'general'")
            )
            conn.execute(text("UPDATE chats SET mode = 'general' WHERE mode IS NULL"))
        if not _has_column(inspector, "chats", "workflow_status"):
            conn.execute(
                text(
                    "ALTER TABLE chats ADD COLUMN workflow_status VARCHAR(32) NOT NULL DEFAULT 'active'"
                )
            )
            conn.execute(
                text("UPDATE chats SET workflow_status = 'active' WHERE workflow_status IS NULL")
            )
        if not _has_column(inspector, "chats", "draft_version"):
            conn.execute(
                text("ALTER TABLE chats ADD COLUMN draft_version INTEGER NOT NULL DEFAULT 1")
            )
            conn.execute(text("UPDATE chats SET draft_version = 1 WHERE draft_version IS NULL"))

    # 2. Extend existing `messages` table with `meta_json`
    if _has_table(inspector, "messages"):
        if not _has_column(inspector, "messages", "meta_json"):
            conn.execute(text(f"ALTER TABLE messages ADD COLUMN meta_json {json_type}"))

    # 3. Create `chat_workflow_contexts`
    conn.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS chat_workflow_contexts (
                chat_id {bigint_type} PRIMARY KEY REFERENCES chats(chat_id) ON DELETE CASCADE,
                selected_resume_id INTEGER REFERENCES resumes(id) ON DELETE SET NULL,
                selected_job_id {bigint_type} REFERENCES jobs(job_id) ON DELETE SET NULL,
                source_search_chat_id {bigint_type},
                job_source VARCHAR(20),
                snapshot_json {json_type},
                resume_builder_state_json {json_type},
                interview_state_json {json_type},
                created_at {ts_type} NOT NULL,
                updated_at {ts_type} NOT NULL
            )
            """
        )
    )

    # 4. Create `workflow_operations`
    conn.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS workflow_operations (
                operation_id {id_type} PRIMARY KEY,
                chat_id {bigint_type} NOT NULL REFERENCES chats(chat_id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                mode VARCHAR(32) NOT NULL,
                action VARCHAR(32) NOT NULL,
                idempotency_key VARCHAR(128),
                status VARCHAR(24) NOT NULL DEFAULT 'processing',
                error_code VARCHAR(64),
                error_message VARCHAR(500),
                result_message_id {bigint_type},
                result_payload_json {json_type},
                created_at {ts_type} NOT NULL,
                updated_at {ts_type} NOT NULL,
                finished_at {ts_type}
            )
            """
        )
    )

    # 5. Create `idempotency_records`
    conn.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS idempotency_records (
                id {id_type} PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                scope VARCHAR(64) NOT NULL,
                scope_target VARCHAR(64) NOT NULL DEFAULT 'global',
                idempotency_key VARCHAR(128) NOT NULL,
                request_hash VARCHAR(64) NOT NULL,
                status VARCHAR(24) NOT NULL DEFAULT 'in_progress',
                http_status INTEGER,
                response_json {json_type},
                operation_id {bigint_type},
                created_at {ts_type} NOT NULL,
                updated_at {ts_type} NOT NULL,
                CONSTRAINT uq_idempotency_user_scope_key UNIQUE (user_id, scope, scope_target, idempotency_key)
            )
            """
        )
    )

    # 6. Create `user_wallets`
    conn.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS user_wallets (
                user_id INTEGER PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
                balance INTEGER NOT NULL DEFAULT 0 CHECK (balance >= 0),
                version INTEGER NOT NULL DEFAULT 1,
                updated_at {ts_type} NOT NULL
            )
            """
        )
    )

    # 7. Create `wallet_reservations`
    conn.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS wallet_reservations (
                reservation_id {id_type} PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                chat_id {bigint_type} REFERENCES chats(chat_id) ON DELETE SET NULL,
                operation_id {bigint_type},
                idempotency_key VARCHAR(128) NOT NULL,
                amount INTEGER NOT NULL CHECK (amount > 0),
                status VARCHAR(24) NOT NULL DEFAULT 'reserved',
                expires_at {ts_type} NOT NULL,
                created_at {ts_type} NOT NULL,
                finalized_at {ts_type},
                CONSTRAINT uq_wallet_reservation_user_key UNIQUE (user_id, idempotency_key)
            )
            """
        )
    )

    # 8. Create `wallet_ledger`
    conn.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS wallet_ledger (
                ledger_id {id_type} PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                reservation_id {bigint_type} REFERENCES wallet_reservations(reservation_id) ON DELETE SET NULL,
                event_type VARCHAR(32) NOT NULL,
                amount_delta INTEGER NOT NULL,
                balance_after INTEGER NOT NULL,
                metadata_json {json_type},
                created_at {ts_type} NOT NULL
            )
            """
        )
    )
