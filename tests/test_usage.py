"""Tests for usage limit control."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

TEST_DB_PATH = Path(__file__).resolve().parent / "tmp_usage.db"
os.environ["IPANIC_DB_PATH"] = str(TEST_DB_PATH)

from server.database import get_connection, get_user_by_phone, increment_daily_usage, init_database, update_user
from server.main import app
from server.services.usage import USAGE_LIMITS, check_usage, get_limit

client = TestClient(app)
SAMPLE_PANIC = "thermalmonitord Missing sensor(s): PRS0"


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


def _login_user(phone: str) -> str:
    client.post("/api/v1/auth/send-code", json={"phone": phone})
    from server.database import get_verify_code
    code = get_verify_code(phone)["code"]
    resp = client.post("/api/v1/auth/login", json={"phone": phone, "code": code})
    return resp.json()["token"]


# --- Unit tests for usage service ---

def test_usage_limits_config():
    assert USAGE_LIMITS[None] == 3
    assert USAGE_LIMITS["user"] == 10
    assert USAGE_LIMITS["vip"] == 999999
    assert USAGE_LIMITS["admin"] == 999999


def test_check_usage_guest():
    allowed, used, limit = check_usage(None)
    assert allowed is True
    assert limit == 3


def test_check_usage_user_allows_initial():
    user = {"id": "fake-id", "role": "user"}
    allowed, used, limit = check_usage(user)
    assert allowed is True
    assert limit == 10


def test_get_limit_by_role():
    assert get_limit(None) == 3
    assert get_limit({"role": "user"}) == 10
    assert get_limit({"role": "vip"}) == 999999
    assert get_limit({"role": "admin"}) == 999999


# --- Integration tests via API ---

def test_guest_diagnose_works():
    resp = client.post(
        "/api/v1/diagnose",
        json={"raw_text": SAMPLE_PANIC},
        headers={"X-User-Token": "guest-test"},
    )
    assert resp.status_code == 200


def test_registered_user_can_diagnose():
    phone = "13900139010"
    token = _login_user(phone)
    headers = {"Authorization": f"Bearer {token}", "X-User-Token": "test"}
    resp = client.post(
        "/api/v1/diagnose",
        json={"raw_text": SAMPLE_PANIC},
        headers=headers,
    )
    assert resp.status_code == 200


def test_usage_limit_enforced_for_registered_user():
    phone = "13900139011"
    token = _login_user(phone)
    headers = {"Authorization": f"Bearer {token}", "X-User-Token": "test"}

    # Use up 10 diagnoses
    for i in range(10):
        resp = client.post(
            "/api/v1/diagnose",
            json={"raw_text": f"{SAMPLE_PANIC} attempt {i}"},
            headers=headers,
        )
        assert resp.status_code == 200, f"Attempt {i} failed: {resp.json()}"

    # 11th should be blocked
    resp = client.post(
        "/api/v1/diagnose",
        json={"raw_text": SAMPLE_PANIC},
        headers=headers,
    )
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "USAGE_LIMIT_EXCEEDED"


def test_vip_unlimited_usage():
    phone = "13900139012"
    token = _login_user(phone)
    headers = {"Authorization": f"Bearer {token}", "X-User-Token": "test"}

    # Upgrade to VIP
    from server.database import update_user
    user = get_user_by_phone(phone)
    from datetime import datetime, timedelta
    vip_expires = (datetime.utcnow() + timedelta(days=30)).isoformat()
    update_user(user["id"], {"role": "vip", "vip_expires_at": vip_expires})

    # Should be able to do many diagnoses
    for i in range(15):
        resp = client.post(
            "/api/v1/diagnose",
            json={"raw_text": f"{SAMPLE_PANIC} vip {i}"},
            headers=headers,
        )
        assert resp.status_code == 200, f"VIP attempt {i} failed"


def test_expired_vip_falls_back_to_user_limit():
    phone = "13900139015"
    token = _login_user(phone)
    user = get_user_by_phone(phone)
    update_user(user["id"], {"role": "vip", "vip_expires_at": "2000-01-01T00:00:00"})

    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}", "X-User-Token": "test"})
    assert resp.status_code == 200
    assert resp.json()["role"] == "user"
    assert resp.json()["daily_remaining"] == 10


def test_history_requires_auth():
    resp = client.get("/api/v1/history")
    assert resp.status_code == 401


def test_history_works_with_auth():
    phone = "13900139013"
    token = _login_user(phone)
    headers = {"Authorization": f"Bearer {token}", "X-User-Token": "test"}

    # Create a diagnosis first
    client.post(
        "/api/v1/diagnose",
        json={"raw_text": SAMPLE_PANIC},
        headers=headers,
    )

    # History should work
    resp = client.get("/api/v1/history", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["total"] >= 1


def test_vip_can_access_full_report():
    phone = "13900139014"
    token = _login_user(phone)
    headers = {"Authorization": f"Bearer {token}", "X-User-Token": "test"}

    # Create a diagnosis
    diag_resp = client.post(
        "/api/v1/diagnose",
        json={"raw_text": SAMPLE_PANIC},
        headers=headers,
    )
    diag_id = diag_resp.json()["diagnosis_id"]

    # Non-VIP: full report should require payment
    resp = client.get(f"/api/v1/report/{diag_id}/full", headers=headers)
    assert resp.status_code == 402

    # Upgrade to VIP
    from server.database import update_user
    from datetime import datetime, timedelta
    user = get_user_by_phone(phone)
    vip_expires = (datetime.utcnow() + timedelta(days=30)).isoformat()
    update_user(user["id"], {"role": "vip", "vip_expires_at": vip_expires})

    # VIP: full report should work
    resp = client.get(f"/api/v1/report/{diag_id}/full", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["report"]


def test_increment_daily_usage():
    from server.database import create_user
    user_id = create_user("13900139099")
    today = date.today().isoformat()

    increment_daily_usage(user_id, today)
    from server.database import get_usage_info
    used, _ = get_usage_info(user_id, today)
    assert used == 1

    increment_daily_usage(user_id, today)
    used, _ = get_usage_info(user_id, today)
    assert used == 2


def test_usage_resets_next_day():
    from server.database import create_user, get_usage_info

    user_id = create_user("13900139098")
    today = date.today().isoformat()
    yesterday = date.fromordinal(date.today().toordinal() - 1).isoformat()

    with get_connection() as connection:
        connection.execute(
            "UPDATE users SET daily_usage_count = ?, last_usage_date = ? WHERE id = ?",
            (10, yesterday, user_id),
        )

    user = {"id": user_id, "role": "user"}
    allowed, used, limit = check_usage(user)
    assert allowed is True
    assert used == 0
    assert limit == 10

    used_today, last_date = get_usage_info(user_id, today)
    assert used_today == 0
    assert last_date == today
