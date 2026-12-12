"""
Standalone database migration script for Google OAuth (Gmail-only login).

Run this file against your existing database to update the `users` table:
    python backend/migrate_google_auth.py
or from inside `backend/`:
    python migrate_google_auth.py

Safe and idempotent: you can run it multiple times without losing any existing data.
"""
import importlib
import os
import sys
from datetime import datetime, timezone

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# Always load backend/.env explicitly regardless of current working directory
load_dotenv(os.path.join(BACKEND_DIR, ".env"), override=False)

from config import Config  # noqa: E402
from migrate import get_applied_versions  # noqa: E402

MIGRATION_VERSION = "002_google_oauth_users"


def main():
    db_url = Config.SQLALCHEMY_DATABASE_URI
    safe_url = db_url.split("@")[-1] if "@" in db_url else db_url
    print(f"Connecting to database ({safe_url})...")

    engine = create_engine(db_url)
    mod = importlib.import_module(f"migrations.{MIGRATION_VERSION}")

    with engine.begin() as conn:
        inspector = inspect(conn)
        if "users" not in inspector.get_table_names():
            print("Table 'users' does not exist yet. Start the backend once or run db.create_all() first.")
            engine.dispose()
            sys.exit(1)

        print("Applying Google OAuth schema updates to 'users' table...")
        mod.upgrade(conn, inspector, engine.dialect.name)

        applied = get_applied_versions(conn)
        if MIGRATION_VERSION not in applied:
            conn.execute(
                text(
                    "INSERT INTO schema_migrations (version, applied_at) VALUES (:v, :ts)"
                ),
                {"v": MIGRATION_VERSION, "ts": datetime.now(timezone.utc).isoformat()},
            )

        updated_inspector = inspect(conn)
        print("Migration completed successfully! Current 'users' columns:")
        for col in updated_inspector.get_columns("users"):
            print(f"  - {col['name']}: type={col['type']}, nullable={col['nullable']}")

    engine.dispose()


if __name__ == "__main__":
    main()
