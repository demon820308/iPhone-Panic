"""Tests for authentication and membership system."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

TEST_DB_PATH = Path(__file__).resolve().parent / "tmp_auth.db"
os.environ["IPANIC_DB_PATH"] = str(TEST_DB_PATH)

from server.database import get_connection, get_user_by_phone, get_user_by_token, hash_token, init_database
from server.main import app

client = TestClient(app)


def _reset_db() -> None:
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    init_database()


@pytest.fixture(autouse=True)
def _setup():
    _reset_db()
    yield
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


def test_send_code_returns_ok():
    resp = client.post("/api/v1/auth/send-code", json={"phone": "13800138000"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_send_code_invalid_phone():
    resp = client.post("/api/v1/auth/send-code", json={"phone": "123"})
    assert resp.status_code == 422


def test_login_creates_user_and_returns_token():
    phone = "13900139000"
    # Send code
    client.post("/api/v1/auth/send-code", json={"phone": phone})
    # Read the code from DB
    from server.database import get_verify_code
    code_row = get_verify_code(phone)
    code = code_row["code"]

    resp = client.post("/api/v1/auth/login", json={"phone": phone, "code": code})
    assert resp.status_code == 200
    data = resp.json()
    assert "token" in data
    assert data["user"]["phone"] == "139****9000"
    assert data["user"]["role"] == "user"

    # Verify user exists in DB
    user = get_user_by_phone(phone)
    assert user is not None
    assert user["phone"] == phone

    with get_connection() as connection:
        token_row = connection.execute(
            "SELECT token FROM user_tokens WHERE user_id = ?",
            (user["id"],),
        ).fetchone()
    assert token_row is not None
    assert token_row["token"] == hash_token(data["token"])
    assert token_row["token"] != data["token"]


def test_login_wrong_code():
    phone = "13900139001"
    client.post("/api/v1/auth/send-code", json={"phone": phone})
    resp = client.post("/api/v1/auth/login", json={"phone": phone, "code": "000000"})
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "INVALID_CODE"


def test_login_without_send_code():
    resp = client.post("/api/v1/auth/login", json={"phone": "13900139002", "code": "123456"})
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "CODE_NOT_SENT"


def test_me_endpoint_requires_auth():
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_me_endpoint_returns_user():
    phone = "13900139003"
    client.post("/api/v1/auth/send-code", json={"phone": phone})
    from server.database import get_verify_code
    code = get_verify_code(phone)["code"]
    login_resp = client.post("/api/v1/auth/login", json={"phone": phone, "code": code})
    token = login_resp.json()["token"]

    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["phone"] == "139****9003"
    assert data["role"] == "user"
    assert "daily_remaining" in data


def test_update_profile():
    phone = "13900139004"
    client.post("/api/v1/auth/send-code", json={"phone": phone})
    from server.database import get_verify_code
    code = get_verify_code(phone)["code"]
    login_resp = client.post("/api/v1/auth/login", json={"phone": phone, "code": code})
    token = login_resp.json()["token"]

    resp = client.put(
        "/api/v1/auth/me",
        json={"nickname": "TestUser"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["nickname"] == "TestUser"


def test_phone_masking():
    phone = "13800138000"
    client.post("/api/v1/auth/send-code", json={"phone": phone})
    from server.database import get_verify_code
    code = get_verify_code(phone)["code"]
    login_resp = client.post("/api/v1/auth/login", json={"phone": phone, "code": code})
    assert login_resp.json()["user"]["phone"] == "138****8000"


def test_token_persistence():
    phone = "13900139005"
    client.post("/api/v1/auth/send-code", json={"phone": phone})
    from server.database import get_verify_code
    code = get_verify_code(phone)["code"]
    login_resp = client.post("/api/v1/auth/login", json={"phone": phone, "code": code})
    token = login_resp.json()["token"]

    # Token should work multiple times
    resp1 = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    resp2 = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp1.status_code == 200
    assert resp2.status_code == 200
    assert resp1.json()["id"] == resp2.json()["id"]


def test_logout():
    phone = "13900139006"
    client.post("/api/v1/auth/send-code", json={"phone": phone})
    from server.database import get_verify_code
    code = get_verify_code(phone)["code"]
    login_resp = client.post("/api/v1/auth/login", json={"phone": phone, "code": code})
    token = login_resp.json()["token"]

    resp = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 401


def test_daily_remaining_decreases():
    phone = "13900139007"
    client.post("/api/v1/auth/send-code", json={"phone": phone})
    from server.database import get_verify_code
    code = get_verify_code(phone)["code"]
    login_resp = client.post("/api/v1/auth/login", json={"phone": phone, "code": code})
    token = login_resp.json()["token"]
    initial_remaining = login_resp.json()["user"]["daily_remaining"]

    # Make a diagnosis to use one count
    headers = {"Authorization": f"Bearer {token}", "X-User-Token": "test"}
    diag_resp = client.post(
        "/api/v1/diagnose",
        json={"raw_text": "thermalmonitord Missing sensor(s): PRS0"},
        headers=headers,
    )
    assert diag_resp.status_code == 200

    # Check remaining decreased
    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.json()["daily_remaining"] == initial_remaining - 1


def test_login_reuses_existing_user_for_same_phone():
    phone = "13900139008"
    client.post("/api/v1/auth/send-code", json={"phone": phone})
    from server.database import get_verify_code

    code = get_verify_code(phone)["code"]
    login_resp = client.post("/api/v1/auth/login", json={"phone": phone, "code": code})
    first_id = get_user_by_phone(phone)["id"]
    first_token = login_resp.json()["token"]

    client.post("/api/v1/auth/send-code", json={"phone": phone})
    code = get_verify_code(phone)["code"]
    login_resp_2 = client.post("/api/v1/auth/login", json={"phone": phone, "code": code})
    second_id = get_user_by_phone(phone)["id"]
    second_token = login_resp_2.json()["token"]

    assert first_id == second_id
    assert first_token != second_token


def test_expired_verify_code_rejected():
    phone = "13900139009"
    client.post("/api/v1/auth/send-code", json={"phone": phone})
    with get_connection() as connection:
        connection.execute(
            "UPDATE verify_codes SET expires_at = ? WHERE phone = ?",
            ("2000-01-01T00:00:00+00:00", phone),
        )

    resp = client.post("/api/v1/auth/login", json={"phone": phone, "code": "123456"})
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "CODE_EXPIRED"


def test_verify_code_attempt_limit_blocks_bruteforce():
    phone = "13900139010"
    client.post("/api/v1/auth/send-code", json={"phone": phone})

    for _ in range(5):
        resp = client.post("/api/v1/auth/login", json={"phone": phone, "code": "000000"})
        assert resp.status_code == 400

    blocked = client.post("/api/v1/auth/login", json={"phone": phone, "code": "000000"})
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "TOO_MANY_ATTEMPTS"


def test_token_expires_after_seven_days():
    phone = "13900139011"
    client.post("/api/v1/auth/send-code", json={"phone": phone})
    from server.database import get_verify_code

    code = get_verify_code(phone)["code"]
    login_resp = client.post("/api/v1/auth/login", json={"phone": phone, "code": code})
    token = login_resp.json()["token"]
    user = get_user_by_phone(phone)

    with get_connection() as connection:
        token_row = connection.execute(
            "SELECT token, expires_at FROM user_tokens WHERE user_id = ?",
            (user["id"],),
        ).fetchone()
    assert token_row is not None
    assert token_row["token"] == hash_token(token)

    with get_connection() as connection:
        connection.execute(
            "UPDATE user_tokens SET expires_at = ? WHERE token = ?",
            ("2000-01-01T00:00:00+00:00", hash_token(token)),
        )

    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 401
