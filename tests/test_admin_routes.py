"""Tests for admin API endpoints."""

from __future__ import annotations

import json
import shutil
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from engine.log_parser import parse_log
from engine.rule_matcher import match_rules
from server.database import create_user, get_connection, init_database, save_user_token, update_user
from server.main import app


@pytest.fixture()
def admin_env(tmp_path, monkeypatch):
    import server.database as db_mod
    import server.routes.admin as admin_routes

    db_path = tmp_path / "test.db"
    monkeypatch.setattr(db_mod, "DB_PATH", db_path)
    init_database()

    rules_path = tmp_path / "rules_v2.json"
    shutil.copyfile(Path("data/rules_v2.json"), rules_path)
    monkeypatch.setattr(admin_routes, "RULES_PATH", rules_path)

    admin_id = create_user("13800000000")
    update_user(admin_id, {"role": "admin"})
    admin_token = uuid.uuid4().hex
    save_user_token(admin_token, admin_id, (datetime.now(UTC) + timedelta(days=7)).isoformat())

    user_id = create_user("13800000001")
    user_token = uuid.uuid4().hex
    save_user_token(user_token, user_id, (datetime.now(UTC) + timedelta(days=7)).isoformat())

    vip_id = create_user("13800000002")
    update_user(vip_id, {"role": "vip", "vip_expires_at": (datetime.now(UTC) + timedelta(days=30)).isoformat()})
    save_user_token(uuid.uuid4().hex, vip_id, (datetime.now(UTC) + timedelta(days=7)).isoformat())

    yesterday = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    today = datetime.now(UTC).isoformat()
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO diagnoses (
                id, created_at, raw_input, input_type, log_type, device_model, ios_version,
                matched_rules, category, primary_suspect, secondary_suspect, confidence_score,
                confidence_label, evidence_level, report_free, report_full, report_tech,
                questionnaire_answers, is_paid, user_token, user_id, ai_fallback_used, ai_report_used
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                today,
                "panic-full alpha",
                "text",
                "panic-full",
                "iPhone 13",
                "iOS 17.5",
                json.dumps(["V2-R0001"], ensure_ascii=False),
                "硬件故障",
                "NAND故障",
                "主板",
                88,
                "高",
                "A",
                "free report 1",
                "full report 1",
                "tech report 1",
                "{}",
                0,
                None,
                user_id,
                0,
                0,
            ),
        )
        connection.execute(
            """
            INSERT INTO diagnoses (
                id, created_at, raw_input, input_type, log_type, device_model, ios_version,
                matched_rules, category, primary_suspect, secondary_suspect, confidence_score,
                confidence_label, evidence_level, report_free, report_full, report_tech,
                questionnaire_answers, is_paid, user_token, user_id, ai_fallback_used, ai_report_used
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                yesterday,
                "panic-base thermalmonitord",
                "text",
                "panic-base",
                "iPhone 14",
                "iOS 17.5",
                json.dumps(["V2-R0001", "V2-R0002"], ensure_ascii=False),
                "传感器/温控",
                "温度异常",
                "热管理",
                72,
                "中",
                "B",
                "free report 2",
                "full report 2",
                "tech report 2",
                "{}",
                1,
                None,
                user_id,
                1,
                0,
            ),
        )
    return {
        "admin_token": admin_token,
        "user_token": user_token,
        "admin_id": admin_id,
        "user_id": user_id,
        "rules_path": rules_path,
    }


@pytest.fixture()
def client(admin_env):
    with TestClient(app) as test_client:
        yield test_client


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_admin_access_control(client, admin_env):
    response = client.get("/api/v1/admin/dashboard", headers=auth_headers(admin_env["user_token"]))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ADMIN_REQUIRED"

    response = client.get("/api/v1/admin/dashboard", headers=auth_headers(admin_env["admin_token"]))
    assert response.status_code == 200
    assert response.json()["today_diagnoses"] == 1


def test_dashboard_stats_match_database(client, admin_env):
    response = client.get("/api/v1/admin/dashboard", headers=auth_headers(admin_env["admin_token"]))
    assert response.status_code == 200
    payload = response.json()
    assert payload["today_diagnoses"] == 1
    assert payload["total_diagnoses"] == 2
    assert payload["total_users"] == 3
    assert payload["vip_users"] == 1
    assert payload["today_ai_calls"] == 0
    assert len(payload["trend"]) == 7
    assert len(payload["categories"]) >= 2
    assert payload["conversion"]["vip_users"] == 1


def test_users_search_role_update_and_disable(client, admin_env):
    response = client.get("/api/v1/admin/users?phone=13800000001", headers=auth_headers(admin_env["admin_token"]))
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["diagnosis_count"] == 2

    expiry = (datetime.now(UTC) + timedelta(days=90)).isoformat()
    response = client.put(
        f"/api/v1/admin/users/{admin_env['user_id']}",
        headers=auth_headers(admin_env["admin_token"]),
        json={"role": "vip", "vip_expires_at": expiry},
    )
    assert response.status_code == 200
    assert response.json()["role"] == "vip"
    assert response.json()["vip_expires_at"] == expiry

    response = client.delete(
        f"/api/v1/admin/users/{admin_env['user_id']}",
        headers=auth_headers(admin_env["admin_token"]),
    )
    assert response.status_code == 200
    assert response.json()["role"] == "disabled"


def test_llm_settings_save_mask_and_test_connection(client, admin_env, monkeypatch):
    response = client.get("/api/v1/admin/settings", headers=auth_headers(admin_env["admin_token"]))
    assert response.status_code == 200
    assert response.json()["api_key_masked"] == ""

    response = client.put(
        "/api/v1/admin/settings",
        headers=auth_headers(admin_env["admin_token"]),
        json={
            "llm_enabled": True,
            "llm_provider": "custom",
            "llm_api_key": "sk-test-secret",
            "llm_model": "demo-model",
            "llm_base_url": "https://example.invalid/v1",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["llm_provider"] == "custom"
    assert payload["llm_api_key"] == ""
    assert payload["api_key_masked"] == "sk-t****cret"

    import server.config as config_mod

    service = config_mod.get_llm_service()
    assert service is not None
    assert service.config.provider == "custom"
    assert service.config.model == "demo-model"

    async def fake_chat(self, system_prompt, user_prompt, temperature=0.3):
        return "OK"

    monkeypatch.setattr("engine.llm_service.LLMService.chat", fake_chat)
    response = client.post("/api/v1/admin/settings/test-llm", headers=auth_headers(admin_env["admin_token"]))
    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["response"] == "OK"
    assert payload["latency_ms"] is not None


def test_diagnoses_filters_and_details(client, admin_env):
    response = client.get(
        "/api/v1/admin/diagnoses?category=%E7%A1%AC%E4%BB%B6%E6%95%85%E9%9A%9C&limit=10",
        headers=auth_headers(admin_env["admin_token"]),
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    item = payload["items"][0]
    assert item["raw_input"] == "panic-full alpha"
    assert item["report_full"] == "full report 1"
    assert item["matched_rules"] == ["V2-R0001"]


def test_rules_search_toggle_and_inactive_skip(client, admin_env):
    response = client.get("/api/v1/admin/rules", headers=auth_headers(admin_env["admin_token"]))
    assert response.status_code == 200
    payload = response.json()
    assert len(payload["items"]) == 119

    first_rule = payload["items"][0]
    search = client.get(
        f"/api/v1/admin/rules?keyword={first_rule['rule_id']}",
        headers=auth_headers(admin_env["admin_token"]),
    )
    assert search.status_code == 200
    assert len(search.json()["items"]) == 1

    response = client.put(
        f"/api/v1/admin/rules/{first_rule['rule_id']}",
        headers=auth_headers(admin_env["admin_token"]),
        json={"status": "Inactive"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "Inactive"

    rules = [
        {
            "rule_id": "TEST-001",
            "status": "Inactive",
            "priority": "P0",
            "category": "测试",
            "rule_name": "alpha rule",
            "keywords_all": [],
            "keywords_any": ["alpha"],
            "keywords_optional": [],
            "keywords_exclude": [],
            "primary_suspect": "alpha suspect",
        }
    ]
    parsed = parse_log("panic-full alpha")
    assert match_rules([], parsed, rules) == []
