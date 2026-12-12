import importlib
import os
import re
import sys

from flask_jwt_extended import create_access_token
from sqlalchemy import create_engine, inspect

from chat_api.extensions import db
from chat_api.models import (
    Chat,
    Message,
    Resume,
    SupportTicket,
    SystemLog,
    User,
    UserWallet,
    WalletLedger,
    WalletReservation,
)
from chat_api.service.billing import credit_wallet_for_fixture

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from scripts.promote_admin import promote_phone_to_admin  # noqa: E402


def _make_admin_headers(app, *, phone: str = "09304339483", username: str = "superadmin"):
    with app.app_context():
        user = User(
            username=username,
            phone_number=phone,
            auth_provider="phone_otp",
            role="admin",
        )
        db.session.add(user)
        db.session.commit()
        user_id = user.user_id
        token = create_access_token(identity=str(user_id))
    return user_id, {"Authorization": f"Bearer {token}"}


def test_promote_phone_09304339483_and_otp_bootstrap_admin(app, client, capsys):
    # 1. Script helper creates admin when user does not exist yet
    with app.app_context():
        user, status = promote_phone_to_admin("09304339483", create_if_missing=True)
        assert status == "created"
        assert user is not None
        assert user.phone_number == "09304339483"
        assert user.role == "admin"

        # 2. Existing non-admin with +98 format gets promoted & normalized
        other = User(
            username="normal_plus98",
            phone_number="+989121112233",
            auth_provider="phone_otp",
            role="user",
        )
        db.session.add(other)
        db.session.commit()

        promoted, status2 = promote_phone_to_admin("09121112233", create_if_missing=False)
        assert status2 == "promoted"
        assert promoted is not None
        assert promoted.role == "admin"
        assert promoted.phone_number == "09121112233"

    # 3. Phone OTP flow for 09304339483 guarantees admin role on login
    with app.app_context():
        existing = User.query.filter_by(phone_number="09304339483").first()
        existing.role = "user"
        db.session.commit()

    capsys.readouterr()
    req_res = client.post("/api/auth/otp/request", json={"phone_number": "09304339483"})
    assert req_res.status_code == 200
    stdout = capsys.readouterr().out
    match = re.search(r"\[SEKEH OTP\] Code\s*:\s*(\d{4,10})", stdout)
    assert match is not None
    otp_code = match.group(1)

    ver_res = client.post(
        "/api/auth/otp/verify",
        json={"phone_number": "09304339483", "code": otp_code},
    )
    assert ver_res.status_code == 200
    body = ver_res.get_json()["data"]
    assert body["user"]["role"] == "admin"
    assert body["user"]["phone_number"] == "09304339483"

    admin_headers = {"Authorization": f"Bearer {body['access_token']}"}
    stats_res = client.get("/api/admin/stats", headers=admin_headers)
    assert stats_res.status_code == 200


def test_non_admin_blocked_from_all_admin_endpoints(app, client, create_user_and_headers):
    _, user_headers = create_user_and_headers("regular_user")

    for method, path in (
        ("GET", "/api/admin/stats"),
        ("GET", "/api/admin/users"),
        ("GET", "/api/admin/tickets"),
        ("GET", "/api/admin/chats"),
        ("GET", "/api/admin/operations"),
        ("GET", "/api/admin/resumes"),
        ("GET", "/api/admin/billing/overview"),
        ("GET", "/api/admin/billing/ledger"),
        ("GET", "/api/admin/billing/reservations"),
        ("GET", "/api/admin/logs"),
        ("GET", "/api/admin/logs/export"),
    ):
        res = client.open(path, method=method, headers=user_headers)
        assert res.status_code == 403
        assert res.get_json()["errorKey"] == "auth.adminRequired"


def test_admin_users_management_wallet_and_role_changes(app, client, create_user_and_headers):
    admin_id, admin_headers = _make_admin_headers(app)
    target_id, _ = create_user_and_headers("target_user")

    # Cannot change own role
    self_role = client.patch(
        f"/api/admin/users/{admin_id}/role",
        json={"role": "user"},
        headers=admin_headers,
    )
    assert self_role.status_code == 400
    assert self_role.get_json()["errorKey"] == "admin.cannotChangeOwnRole"

    # Update user info
    upd = client.patch(
        f"/api/admin/users/{target_id}",
        json={"full_name": "Target Person", "phone_number": "+989123334455"},
        headers=admin_headers,
    )
    assert upd.status_code == 200
    assert upd.get_json()["data"]["user"]["full_name"] == "Target Person"
    assert upd.get_json()["data"]["user"]["phone_number"] == "09123334455"

    # Credit and debit wallet
    credit = client.post(
        f"/api/admin/users/{target_id}/wallet",
        json={"amount_delta": 50, "reason": "support bonus"},
        headers=admin_headers,
    )
    assert credit.status_code == 200
    assert credit.get_json()["data"]["balance"] == 50

    debit = client.post(
        f"/api/admin/users/{target_id}/wallet",
        json={"amount_delta": -20, "reason": "manual correction"},
        headers=admin_headers,
    )
    assert debit.status_code == 200
    assert debit.get_json()["data"]["balance"] == 30

    over_debit = client.post(
        f"/api/admin/users/{target_id}/wallet",
        json={"amount_delta": -100, "reason": "too much"},
        headers=admin_headers,
    )
    assert over_debit.status_code == 400
    assert over_debit.get_json()["errorKey"] == "admin.insufficientWalletBalance"

    # Promote target user to admin
    role_res = client.patch(
        f"/api/admin/users/{target_id}/role",
        json={"role": "admin"},
        headers=admin_headers,
    )
    assert role_res.status_code == 200
    assert role_res.get_json()["data"]["user"]["role"] == "admin"

    # User detail includes counts and ledger
    detail = client.get(f"/api/admin/users/{target_id}", headers=admin_headers)
    assert detail.status_code == 200
    detail_data = detail.get_json()["data"]
    assert detail_data["wallet_balance"] == 30
    assert len(detail_data["recent_ledger"]) == 2


def test_admin_jobs_chats_resumes_billing_and_dashboard(
    app, client, create_user_and_headers, seed_jobs
):
    _, admin_headers = _make_admin_headers(app)
    uid, _ = create_user_and_headers("activity_user")
    seed_jobs(2)

    with app.app_context():
        chat = Chat(user_id=uid, title="Sample Search", mode="job_search", workflow_status="completed")
        db.session.add(chat)
        db.session.flush()
        db.session.add(Message(chat_id=chat.chat_id, role="user", content="Find me python jobs"))
        resume = Resume(user_id=uid, title="Python CV", content="3 years Python and Flask")
        db.session.add(resume)
        db.session.commit()
        chat_id = chat.chat_id
        resume_id = resume.id
        credit_wallet_for_fixture(uid, 40, reason="seed")

    # Create job
    create_job = client.post(
        "/api/admin/jobs",
        json={
            "job_url": "https://jobs.example.com/new-admin-job",
            "job_title": "Backend Engineer",
            "company_name": "Sekeh Tech",
            "location": "Tehran",
            "source_site": "Manual",
            "requirements": ["Python", "PostgreSQL"],
            "raw_text": "Develop backend APIs.",
        },
        headers=admin_headers,
    )
    assert create_job.status_code == 201
    assert create_job.get_json()["data"]["has_embedding"] is False

    # Duplicate URL rejected
    dup_job = client.post(
        "/api/admin/jobs",
        json={
            "job_url": "https://jobs.example.com/new-admin-job",
            "job_title": "Duplicate",
            "company_name": "Sekeh Tech",
            "raw_text": "Duplicate",
        },
        headers=admin_headers,
    )
    assert dup_job.status_code == 409
    assert dup_job.get_json()["errorKey"] == "admin.jobUrlExists"

    # Filter jobs by has_embedding=false
    no_emb = client.get("/api/admin/jobs?has_embedding=false", headers=admin_headers)
    assert no_emb.status_code == 200
    assert no_emb.get_json()["data"]["total"] == 1

    # Chats & resumes
    chats = client.get("/api/admin/chats", headers=admin_headers)
    assert chats.status_code == 200
    assert chats.get_json()["data"]["total"] == 1

    chat_detail = client.get(f"/api/admin/chats/{chat_id}", headers=admin_headers)
    assert chat_detail.status_code == 200
    assert len(chat_detail.get_json()["data"]["chat"]["messages"]) == 1

    resumes = client.get("/api/admin/resumes", headers=admin_headers)
    assert resumes.status_code == 200
    assert resumes.get_json()["data"]["total"] == 1

    resume_detail = client.get(f"/api/admin/resumes/{resume_id}", headers=admin_headers)
    assert resume_detail.status_code == 200
    assert "Python and Flask" in resume_detail.get_json()["data"]["resume"]["content"]

    # Billing endpoints
    ov = client.get("/api/admin/billing/overview", headers=admin_headers)
    assert ov.status_code == 200
    assert ov.get_json()["data"]["total_balance"] == 40

    ledger = client.get("/api/admin/billing/ledger", headers=admin_headers)
    assert ledger.status_code == 200
    assert ledger.get_json()["data"]["total"] >= 1

    reconcile = client.post("/api/admin/billing/reconcile", headers=admin_headers)
    assert reconcile.status_code == 200

    # Rich dashboard stats
    stats = client.get("/api/admin/stats", headers=admin_headers)
    assert stats.status_code == 200
    s = stats.get_json()["data"]
    assert s["total_jobs"] == 3
    assert s["jobs"]["with_embedding"] == 2
    assert s["jobs"]["without_embedding"] == 1
    assert len(s["daily_trend"]) == 7

    # Delete resume and chat
    assert client.delete(f"/api/admin/resumes/{resume_id}", headers=admin_headers).status_code == 200
    assert client.delete(f"/api/admin/chats/{chat_id}", headers=admin_headers).status_code == 200


def test_support_tickets_end_to_end_and_ownership(app, client, create_user_and_headers):
    _, admin_headers = _make_admin_headers(app)
    _, alice_headers = create_user_and_headers("alice_support")
    _, bob_headers = create_user_and_headers("bob_support")

    # Alice creates a ticket
    create_res = client.post(
        "/api/support/tickets",
        json={
            "subject": "Cannot export resume PDF",
            "category": "technical",
            "priority": "high",
            "message": "Whenever I click download PDF, nothing downloads.",
        },
        headers=alice_headers,
    )
    assert create_res.status_code == 201
    ticket = create_res.get_json()["data"]["ticket"]
    ticket_id = ticket["ticket_id"]
    assert ticket["status"] == "open"
    assert ticket["ticket_code"].startswith("TKT-")
    assert len(ticket["messages"]) == 1

    # Bob cannot access or reply to Alice's ticket
    assert client.get(f"/api/support/tickets/{ticket_id}", headers=bob_headers).status_code == 404
    assert (
        client.post(
            f"/api/support/tickets/{ticket_id}/messages",
            json={"body": "Sneaky reply"},
            headers=bob_headers,
        ).status_code
        == 404
    )

    # Admin sees ticket in admin list and replies
    admin_list = client.get("/api/admin/tickets?status=open", headers=admin_headers)
    assert admin_list.status_code == 200
    assert admin_list.get_json()["data"]["total"] == 1
    assert admin_list.get_json()["data"]["counts_by_status"]["open"] == 1

    admin_reply = client.post(
        f"/api/admin/tickets/{ticket_id}/reply",
        json={"body": "We fixed the font path; please try again.", "status": "answered"},
        headers=admin_headers,
    )
    assert admin_reply.status_code == 201
    assert admin_reply.get_json()["data"]["ticket"]["status"] == "answered"

    # Admin updates internal note
    note_res = client.patch(
        f"/api/admin/tickets/{ticket_id}",
        json={"admin_note": "Verified on production font cache"},
        headers=admin_headers,
    )
    assert note_res.status_code == 200
    assert note_res.get_json()["data"]["ticket"]["admin_note"] == "Verified on production font cache"

    # Alice views thread (sees admin reply, does NOT see internal admin_note)
    alice_get = client.get(f"/api/support/tickets/{ticket_id}", headers=alice_headers)
    assert alice_get.status_code == 200
    alice_ticket = alice_get.get_json()["data"]["ticket"]
    assert "admin_note" not in alice_ticket
    assert len(alice_ticket["messages"]) == 2
    assert alice_ticket["messages"][1]["sender_role"] == "admin"

    # Alice closes ticket, then cannot reply anymore
    close_res = client.patch(f"/api/support/tickets/{ticket_id}/close", headers=alice_headers)
    assert close_res.status_code == 200
    assert close_res.get_json()["data"]["ticket"]["status"] == "closed"

    blocked_reply = client.post(
        f"/api/support/tickets/{ticket_id}/messages",
        json={"body": "One more thing"},
        headers=alice_headers,
    )
    assert blocked_reply.status_code == 409
    assert blocked_reply.get_json()["errorKey"] == "support.ticketClosed"


def test_detailed_system_logs_capture_redaction_and_export(app, client, create_user_and_headers):
    _, admin_headers = _make_admin_headers(app)
    _, user_headers = create_user_and_headers("log_user")

    # Trigger a logged POST with sensitive field and an error response
    bad_ticket = client.post(
        "/api/support/tickets",
        json={"subject": "", "message": "hi", "password": "super-secret-value"},
        headers=user_headers,
    )
    assert bad_ticket.status_code == 400
    req_id = bad_ticket.headers.get("X-Request-Id")
    assert req_id

    # Admin fetches logs filtered by request_id
    logs_res = client.get(f"/api/admin/logs?request_id={req_id}", headers=admin_headers)
    assert logs_res.status_code == 200
    logs_data = logs_res.get_json()["data"]
    assert logs_data["total"] >= 1
    log_row = logs_data["logs"][0]
    assert log_row["level"] == "warning"
    assert log_row["status_code"] == 400
    assert log_row["error_key"] == "support.subjectRequired"
    assert log_row["actor_username"] == "log_user"

    # Detail endpoint redacts sensitive keys
    detail = client.get(f"/api/admin/logs/{log_row['log_id']}", headers=admin_headers)
    assert detail.status_code == 200
    details_json = detail.get_json()["data"]["log"]["details"]
    assert details_json["request_body"]["password"] == "[REDACTED]"

    # CSV and JSON exports work
    csv_res = client.get("/api/admin/logs/export?format=csv", headers=admin_headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.content_type
    assert "log_id,created_at,level" in csv_res.get_data(as_text=True)

    json_res = client.get("/api/admin/logs/export?format=json", headers=admin_headers)
    assert json_res.status_code == 200
    assert "application/json" in json_res.content_type


def test_migration_006_is_idempotent(tmp_path):
    db_file = tmp_path / "mig006.sqlite"
    engine = create_engine(f"sqlite:///{db_file}")
    mod = importlib.import_module("migrations.006_admin_logs_and_support_tickets")

    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username VARCHAR(255) NOT NULL,
                phone_number VARCHAR(20),
                role VARCHAR(20) NOT NULL DEFAULT 'user'
            )
            """
        )
        conn.exec_driver_sql(
            "INSERT INTO users (username, phone_number, role) VALUES ('u1', '+989304339483', 'user')"
        )

    # First run
    with engine.begin() as conn:
        mod.upgrade(conn, inspect(conn), "sqlite")
    # Second run (idempotent)
    with engine.begin() as conn:
        mod.upgrade(conn, inspect(conn), "sqlite")

    with engine.begin() as conn:
        tables = set(inspect(conn).get_table_names())
        assert {"system_logs", "support_tickets", "support_ticket_messages"} <= tables
        row = conn.exec_driver_sql(
            "SELECT phone_number, role FROM users WHERE username='u1'"
        ).fetchone()
        assert row[0] == "09304339483"
        assert row[1] == "admin"

    engine.dispose()
