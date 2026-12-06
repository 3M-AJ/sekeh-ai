import importlib
import os
import tempfile

from sqlalchemy import create_engine, inspect, text

from chat_api.extensions import db
from chat_api.models import User
from chat_api.service.google_auth import GoogleAuthError


def test_password_endpoints_are_removed(client, create_user_and_headers):
    assert client.post("/api/auth/login", json={"username": "a", "password": "b"}).status_code == 404
    assert client.post("/api/auth/register", json={"username": "a", "password": "b"}).status_code == 404

    _, headers = create_user_and_headers("alice")
    resp = client.patch(
        "/api/user/me/password",
        json={"current_password": "old", "new_password": "NewPassword1"},
        headers=headers,
    )
    assert resp.status_code == 404


def test_google_auth_signup_and_login_flow(client, app, monkeypatch):
    def fake_verify(*, access_token=None, id_token=None, expected_client_id="", timeout=10):
        assert access_token == "valid-google-token"
        assert expected_client_id == "test-google-client-id.apps.googleusercontent.com"
        return {
            "sub": "google-sub-12345",
            "email": "mohammad.test@gmail.com",
            "full_name": "Mohammad Test",
            "avatar_url": "https://lh3.googleusercontent.com/a/avatar1",
        }

    monkeypatch.setattr("chat_api.routes.auth.verify_google_token", fake_verify)

    # First sign-in creates the user
    resp1 = client.post("/api/auth/google", json={"access_token": "valid-google-token"})
    assert resp1.status_code == 200
    body1 = resp1.get_json()
    assert body1["data"]["is_new_user"] is True
    assert body1["data"]["access_token"]
    assert body1["data"]["refresh_token"]
    assert body1["data"]["user"]["email"] == "mohammad.test@gmail.com"
    assert body1["data"]["user"]["username"] == "mohammad.test"
    assert body1["data"]["user"]["full_name"] == "Mohammad Test"
    assert body1["data"]["user"]["avatar_url"] == "https://lh3.googleusercontent.com/a/avatar1"
    assert body1["data"]["user"]["auth_provider"] == "google"

    # Second sign-in logs into the same user
    resp2 = client.post("/api/auth/google", json={"access_token": "valid-google-token"})
    assert resp2.status_code == 200
    body2 = resp2.get_json()
    assert body2["data"]["is_new_user"] is False
    assert body2["data"]["user"]["user_id"] == body1["data"]["user"]["user_id"]

    # Verify JWT works on /api/user/me
    me_resp = client.get(
        "/api/user/me",
        headers={"Authorization": f"Bearer {body2['data']['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.get_json()["data"]["user"]["email"] == "mohammad.test@gmail.com"


def test_google_auth_links_existing_email_user(client, app, monkeypatch):
    with app.app_context():
        legacy_user = User(
            username="legacy_user",
            email="legacy@gmail.com",
            password_hash="legacy-hash",
            auth_provider="google",
            role="admin",
        )
        db.session.add(legacy_user)
        db.session.commit()
        legacy_id = legacy_user.user_id

    def fake_verify(*, access_token=None, id_token=None, expected_client_id="", timeout=10):
        return {
            "sub": "google-sub-linked-99",
            "email": "legacy@gmail.com",
            "full_name": "Legacy Admin",
            "avatar_url": "https://lh3.googleusercontent.com/a/legacy",
        }

    monkeypatch.setattr("chat_api.routes.auth.verify_google_token", fake_verify)

    resp = client.post("/api/auth/google", json={"access_token": "tok"})
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["is_new_user"] is False
    assert data["user"]["user_id"] == legacy_id
    assert data["user"]["role"] == "admin"
    assert data["user"]["full_name"] == "Legacy Admin"

    with app.app_context():
        refreshed = db.session.get(User, legacy_id)
        assert refreshed.google_id == "google-sub-linked-99"


def test_google_auth_error_cases(client, app, monkeypatch):
    # Missing token
    resp = client.post("/api/auth/google", json={})
    assert resp.status_code == 400
    assert resp.get_json()["errorKey"] == "auth.googleTokenRequired"

    # Unverified email
    def fake_unverified(**kwargs):
        raise GoogleAuthError("auth.googleEmailUnverified")

    monkeypatch.setattr("chat_api.routes.auth.verify_google_token", fake_unverified)
    resp = client.post("/api/auth/google", json={"access_token": "tok"})
    assert resp.status_code == 403
    assert resp.get_json()["errorKey"] == "auth.googleEmailUnverified"

    # Server not configured
    app.config["GOOGLE_CLIENT_ID"] = ""
    monkeypatch.undo()
    resp = client.post("/api/auth/google", json={"access_token": "tok"})
    assert resp.status_code == 503
    assert resp.get_json()["errorKey"] == "auth.googleNotConfigured"


def test_migration_002_upgrades_legacy_users_table_idempotently():
    fd, path = tempfile.mkstemp(suffix=".sqlite")
    os.close(fd)
    engine = create_engine(f"sqlite:///{path}")
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    CREATE TABLE users (
                        user_id INTEGER PRIMARY KEY,
                        username VARCHAR(255) NOT NULL UNIQUE,
                        email VARCHAR(255) UNIQUE,
                        phone_number VARCHAR(20) UNIQUE,
                        password_hash VARCHAR(255) NOT NULL,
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
                    INSERT INTO users (user_id, username, email, password_hash, role, created_at, updated_at)
                    VALUES (1, 'olduser', 'old@gmail.com', 'hash123', 'user', '2026-01-01 00:00:00', '2026-01-01 00:00:00')
                    """
                )
            )

        mig = importlib.import_module("migrations.002_google_oauth_users")

        # Run twice to verify idempotency
        for _ in range(2):
            with engine.begin() as conn:
                mig.upgrade(conn, inspect(conn), engine.dialect.name)

        with engine.begin() as conn:
            cols = {c["name"]: c for c in inspect(conn).get_columns("users")}
            assert "google_id" in cols
            assert "full_name" in cols
            assert "avatar_url" in cols
            assert "auth_provider" in cols
            assert cols["password_hash"]["nullable"] is True

            # Verify we can insert a Google-only user with NULL password_hash
            conn.execute(
                text(
                    """
                    INSERT INTO users (user_id, google_id, username, email, full_name, avatar_url, auth_provider, password_hash, role, created_at, updated_at)
                    VALUES (2, 'g-sub-2', 'newgoogle', 'new@gmail.com', 'New User', 'https://img', 'google', NULL, 'user', '2026-01-02 00:00:00', '2026-01-02 00:00:00')
                    """
                )
            )
            count = conn.execute(text("SELECT COUNT(*) FROM users")).scalar()
            assert count == 2
    finally:
        engine.dispose()
        if os.path.exists(path):
            os.remove(path)
