"""
Versioned, repeatable database migration runner for Sekeh AI backend.

Supports both PostgreSQL (including existing production-like schemas) and SQLite.
Usage:
    python migrate.py upgrade
    python migrate.py status
"""
import importlib
import os
import sys
from datetime import datetime, timezone
from sqlalchemy import create_engine, inspect, text

from config import Config

MIGRATIONS = [
    "001_independent_modes_and_wallet",
    "002_google_oauth_users",
    "003_resume_builder_sessions",
    "004_phone_otp_codes",
    "005_nullable_user_email",
    "006_admin_logs_and_support_tickets",
]


def _ensure_tracking_table(conn):
    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version VARCHAR(128) PRIMARY KEY,
                applied_at VARCHAR(64) NOT NULL
            )
            """
        )
    )


def get_applied_versions(conn) -> set[str]:
    _ensure_tracking_table(conn)
    rows = conn.execute(text("SELECT version FROM schema_migrations")).fetchall()
    return {row[0] for row in rows}


def run_migrations(database_url: str | None = None) -> list[str]:
    url = database_url or Config.SQLALCHEMY_DATABASE_URI
    engine = create_engine(url)
    applied_now = []

    with engine.begin() as conn:
        applied = get_applied_versions(conn)
        inspector = inspect(conn)

        for version in MIGRATIONS:
            if version in applied:
                continue
            mod = importlib.import_module(f"migrations.{version}")
            mod.upgrade(conn, inspector, engine.dialect.name)
            conn.execute(
                text(
                    "INSERT INTO schema_migrations (version, applied_at) VALUES (:v, :ts)"
                ),
                {"v": version, "ts": datetime.now(timezone.utc).isoformat()},
            )
            applied_now.append(version)

    engine.dispose()
    return applied_now


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "upgrade"
    if cmd == "upgrade":
        applied = run_migrations()
        if applied:
            print("Applied migrations:", ", ".join(applied))
        else:
            print("Database is already up to date.")
    elif cmd == "status":
        engine = create_engine(Config.SQLALCHEMY_DATABASE_URI)
        with engine.begin() as conn:
            applied = get_applied_versions(conn)
        engine.dispose()
        for version in MIGRATIONS:
            mark = "APPLIED" if version in applied else "PENDING"
            print(f"[{mark}] {version}")
    else:
        print(f"Unknown command: {cmd}. Use 'upgrade' or 'status'.")
        sys.exit(1)


if __name__ == "__main__":
    # Ensure backend/ is on sys.path
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
