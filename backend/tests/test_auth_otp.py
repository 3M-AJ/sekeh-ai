"""Email OTP signup and email-login tests."""


def test_signup_otp_flow_and_login(client, app):
    email = "newuser@example.com"
    password = "Pass1234!"

    r = client.post("/api/auth/request-otp", json={"email": email})
    assert r.status_code == 200, r.get_json()
    body = r.get_json()
    assert body["data"]["email"] == email
    otp = body["data"]["dev_otp"]
    assert otp and len(otp) == 6

    r = client.post("/api/auth/verify-otp", json={"email": email, "code": otp})
    assert r.status_code == 200, r.get_json()
    signup_token = r.get_json()["data"]["signup_token"]
    assert signup_token

    r = client.post(
        "/api/auth/complete-signup",
        json={
            "signup_token": signup_token,
            "password": password,
            "confirm_password": password,
        },
    )
    assert r.status_code == 201, r.get_json()
    data = r.get_json()["data"]
    assert data["user"]["email"] == email
    assert "username" not in data["user"]
    assert data["access_token"]
    assert data["refresh_token"]

    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["data"]["user"]["email"] == email


def test_skip_signup_otp_issues_token_without_email(client, app):
    app.config["SKIP_SIGNUP_OTP"] = True
    email = "skipotp@example.com"
    password = "Pass1234!"

    r = client.post("/api/auth/request-otp", json={"email": email})
    assert r.status_code == 200, r.get_json()
    data = r.get_json()["data"]
    assert data["email"] == email
    assert data["otp_skipped"] is True
    assert data["signup_token"]
    assert "dev_otp" not in data

    r = client.post(
        "/api/auth/complete-signup",
        json={
            "signup_token": data["signup_token"],
            "password": password,
            "confirm_password": password,
        },
    )
    assert r.status_code == 201, r.get_json()
    assert r.get_json()["data"]["user"]["email"] == email


def test_request_otp_rejects_existing_email(client, create_user_and_headers):
    create_user_and_headers(email="taken@example.com")
    r = client.post("/api/auth/request-otp", json={"email": "taken@example.com"})
    assert r.status_code == 409
    assert r.get_json()["errorKey"] == "auth.emailExists"


def test_verify_otp_rejects_bad_code(client):
    email = "otpfail@example.com"
    r = client.post("/api/auth/request-otp", json={"email": email})
    assert r.status_code == 200

    r = client.post("/api/auth/verify-otp", json={"email": email, "code": "000000"})
    assert r.status_code == 400
    assert r.get_json()["errorKey"] == "auth.otpInvalid"


def test_complete_signup_password_mismatch(client):
    email = "mismatch@example.com"
    r = client.post("/api/auth/request-otp", json={"email": email})
    otp = r.get_json()["data"]["dev_otp"]
    r = client.post("/api/auth/verify-otp", json={"email": email, "code": otp})
    token = r.get_json()["data"]["signup_token"]

    r = client.post(
        "/api/auth/complete-signup",
        json={
            "signup_token": token,
            "password": "Pass1234!",
            "confirm_password": "Pass9999!",
        },
    )
    assert r.status_code == 400
    assert r.get_json()["errorKey"] == "auth.passwordMismatch"


def test_login_wrong_password(client, create_user_and_headers):
    create_user_and_headers(email="login@example.com", password="Pass1234!")
    r = client.post(
        "/api/auth/login",
        json={"email": "login@example.com", "password": "Wrong999!"},
    )
    assert r.status_code == 401
    assert r.get_json()["errorKey"] == "auth.wrongUserInfo"


def test_profile_rejects_email_change(client, create_user_and_headers):
    _user_id, headers = create_user_and_headers(email="stay@example.com")
    r = client.patch(
        "/api/user/me",
        headers=headers,
        json={"email": "other@example.com"},
    )
    assert r.status_code == 400
    assert r.get_json()["errorKey"] == "users.emailImmutable"


def test_resend_cooldown(client, app):
    email = "cooldown@example.com"
    r = client.post("/api/auth/request-otp", json={"email": email})
    assert r.status_code == 200
    r = client.post("/api/auth/request-otp", json={"email": email})
    assert r.status_code == 429
    assert r.get_json()["errorKey"] == "auth.otpResendCooldown"
