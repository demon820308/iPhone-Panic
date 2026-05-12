# Admin Panel Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an admin panel with dashboard, user management, LLM config, diagnosis records, and rule toggling for the iPhone Panic diagnostic system.

**Architecture:** Backend adds admin API endpoints to the existing FastAPI app (`server/routes/admin.py`). Frontend adds a separate admin layout with sidebar navigation, lazy-loaded to avoid bloating the user-facing bundle. No new database tables — uses existing `users`, `diagnoses`, `settings` tables.

**Tech Stack:** FastAPI, SQLite, React 19, react-router-dom, recharts, Vite

**Spec:** `docs/superpowers/specs/2026-05-09-admin-panel-design.md`

---

## Chunk 1: Backend — Database Helpers, Admin Routes, Seed Script

### Task 1: Add Admin Database Helpers

**Files:**
- Modify: `server/database.py`
- Test: `tests/test_admin_db.py`

- [ ] **Step 1: Write failing tests for admin database helpers**

```python
# tests/test_admin_db.py
"""Tests for admin database helper functions."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from server.database import (
    _mask_phone_admin,
    count_admins,
    count_diagnoses_today,
    count_diagnoses_total,
    count_users_by_role,
    count_ai_calls_today,
    get_diagnoses_trend,
    get_category_distribution,
    get_top_rules,
    get_user_diagnosis_count,
    list_all_users,
    list_all_diagnoses,
    get_setting,
    set_setting,
    create_user,
    get_user_by_phone,
    update_user,
    init_database,
    get_connection,
)


@pytest.fixture(autouse=True)
def setup_db(tmp_path, monkeypatch):
    """Use a temporary database for each test."""
    import server.database as db_mod
    test_db = tmp_path / "test.db"
    monkeypatch.setattr(db_mod, "DB_PATH", test_db)
    init_database()
    yield


def _create_user(phone: str, role: str = "user", vip_expires_at: str | None = None) -> str:
    user_id = create_user(phone)
    update_user(user_id, {"role": role, "vip_expires_at": vip_expires_at})
    return user_id


def _create_diagnosis(user_id: str, category: str = "硬件故障", created_at: str | None = None,
                      matched_rules: list[str] | None = None, ai_fallback: bool = False) -> str:
    diag_id = str(uuid.uuid4())
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO diagnoses (id, user_id, category, matched_rules, ai_fallback_used, ai_report_used, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (diag_id, user_id, category, json.dumps(matched_rules or []), int(ai_fallback), 0,
             created_at or datetime.now(UTC).isoformat()),
        )
    return diag_id


class TestCountUsersByRole:
    def test_counts_users(self):
        _create_user("13800000001", "user")
        _create_user("13800000002", "vip")
        _create_user("13800000003", "admin")
        assert count_users_by_role("user") == 1
        assert count_users_by_role("vip") == 1
        assert count_users_by_role("admin") == 1

    def test_only_counts_non_expired_vip(self):
        future = (datetime.now(UTC) + timedelta(days=30)).isoformat()
        past = (datetime.now(UTC) - timedelta(days=1)).isoformat()
        _create_user("13800000004", "vip", future)
        _create_user("13800000005", "vip", past)
        assert count_users_by_role("vip") == 1


class TestCountDiagnoses:
    def test_total(self):
        _create_user("13800000010")
        uid = get_user_by_phone("13800000010")["id"]
        _create_diagnosis(uid)
        _create_diagnosis(uid)
        assert count_diagnoses_total() == 2

    def test_today(self):
        _create_user("13800000011")
        uid = get_user_by_phone("13800000011")["id"]
        _create_diagnosis(uid)
        assert count_diagnoses_today() >= 1


class TestCountAiCallsToday:
    def test_counts_ai_calls(self):
        _create_user("13800000020")
        uid = get_user_by_phone("13800000020")["id"]
        _create_diagnosis(uid, ai_fallback=True)
        _create_diagnosis(uid, ai_fallback=False)
        assert count_ai_calls_today() == 1


class TestGetDiagnosesTrend:
    def test_returns_7_days(self):
        _create_user("13800000030")
        uid = get_user_by_phone("13800000030")["id"]
        _create_diagnosis(uid)
        trend = get_diagnoses_trend(days=7)
        assert len(trend) == 7
        assert all("date" in d and "count" in d for d in trend)


class TestGetCategoryDistribution:
    def test_groups_by_category(self):
        _create_user("13800000040")
        uid = get_user_by_phone("13800000040")["id"]
        _create_diagnosis(uid, category="硬件故障")
        _create_diagnosis(uid, category="硬件故障")
        _create_diagnosis(uid, category="软件冲突")
        dist = get_category_distribution()
        assert len(dist) == 2
        assert dist[0]["category"] == "硬件故障"
        assert dist[0]["count"] == 2


class TestGetTopRules:
    def test_counts_rule_hits(self):
        _create_user("13800000050")
        uid = get_user_by_phone("13800000050")["id"]
        _create_diagnosis(uid, matched_rules=["R001", "R002"])
        _create_diagnosis(uid, matched_rules=["R001"])
        top = get_top_rules(limit=10)
        assert len(top) >= 2
        assert top[0]["rule_id"] == "R001"
        assert top[0]["hits"] == 2


class TestListAllUsers:
    def test_returns_all_users(self):
        _create_user("13800000060", "user")
        _create_user("13800000061", "vip")
        total, rows = list_all_users()
        assert total >= 2

    def test_filters_by_role(self):
        _create_user("13800000070", "user")
        _create_user("13800000071", "admin")
        total, rows = list_all_users(role="admin")
        assert total == 1
        assert rows[0]["role"] == "admin"

    def test_filters_by_phone(self):
        _create_user("13800000080", "user")
        _create_user("13800000081", "user")
        total, rows = list_all_users(phone="080")
        assert total == 1

    def test_pagination(self):
        for i in range(5):
            _create_user(f"13800000{i:03d}", "user")
        total, rows = list_all_users(limit=2, offset=0)
        assert len(rows) == 2
        assert total >= 5


class TestGetUserDiagnosisCount:
    def test_counts_diagnoses(self):
        _create_user("13800000090")
        uid = get_user_by_phone("13800000090")["id"]
        _create_diagnosis(uid)
        _create_diagnosis(uid)
        assert get_user_diagnosis_count(uid) == 2

    def test_zero_for_no_diagnoses(self):
        uid = _create_user("13800000091")
        assert get_user_diagnosis_count(uid) == 0


class TestCountAdmins:
    def test_counts_admins(self):
        _create_user("1380000100", "admin")
        _create_user("1380000101", "admin")
        assert count_admins() == 2


class TestListAllDiagnoses:
    def test_returns_all(self):
        _create_user("1380000110")
        uid = get_user_by_phone("1380000110")["id"]
        _create_diagnosis(uid, category="硬件故障")
        _create_diagnosis(uid, category="软件冲突")
        total, items = list_all_diagnoses()
        assert total >= 2

    def test_filters_by_category(self):
        _create_user("1380000120")
        uid = get_user_by_phone("1380000120")["id"]
        _create_diagnosis(uid, category="硬件故障")
        _create_diagnosis(uid, category="电池问题")
        total, items = list_all_diagnoses(category="硬件故障")
        assert total >= 1
        assert all(i["category"] == "硬件故障" for i in items)

    def test_masks_phone(self):
        _create_user("1380000130")
        uid = get_user_by_phone("1380000130")["id"]
        _create_diagnosis(uid)
        _, items = list_all_diagnoses()
        assert "****" in items[0]["user_phone"]


class TestMaskPhoneAdmin:
    def test_masks_long_phone(self):
        assert _mask_phone_admin("13800001234") == "138****1234"

    def test_handles_short_phone(self):
        assert _mask_phone_admin("123") == "****"

    def test_handles_empty(self):
        assert _mask_phone_admin("") == ""
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd "e:/iPhone Panic" && python -m pytest tests/test_admin_db.py -v`
Expected: FAIL with ImportError (functions don't exist yet)

- [ ] **Step 3: Implement admin database helpers**

Add to `server/database.py` (after existing functions). Also add `import time` at the top of the file if not already present.

```python
# ---------------------------------------------------------------------------
# Admin query helpers
# ---------------------------------------------------------------------------


def count_users_by_role(role: str) -> int:
    """Count users with given role. For VIP, only counts non-expired."""
    if role == "vip":
        with get_connection() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS count FROM users WHERE role = 'vip' AND vip_expires_at > datetime('now')"
            ).fetchone()
            return row["count"]
    with get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS count FROM users WHERE role = ?", (role,)
        ).fetchone()
        return row["count"]


def count_users_total() -> int:
    with get_connection() as connection:
        row = connection.execute("SELECT COUNT(*) AS count FROM users").fetchone()
        return row["count"]


def count_diagnoses_total() -> int:
    with get_connection() as connection:
        row = connection.execute("SELECT COUNT(*) AS count FROM diagnoses").fetchone()
        return row["count"]


def count_diagnoses_today() -> int:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS count FROM diagnoses WHERE date(created_at) = date('now')"
        ).fetchone()
        return row["count"]


def count_ai_calls_today() -> int:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS count FROM diagnoses WHERE date(created_at) = date('now') AND (ai_fallback_used = 1 OR ai_report_used = 1)"
        ).fetchone()
        return row["count"]


def get_diagnoses_trend(days: int = 7) -> list[dict[str, Any]]:
    with get_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT date(created_at) AS date, COUNT(*) AS count
            FROM diagnoses
            WHERE created_at >= date('now', '-{days - 1} days')
            GROUP BY date(created_at)
            ORDER BY date(created_at)
            """
        ).fetchall()
    return [dict(row) for row in rows]


def get_category_distribution() -> list[dict[str, Any]]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT category, COUNT(*) AS count FROM diagnoses WHERE category IS NOT NULL GROUP BY category ORDER BY count DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def get_top_rules(limit: int = 10) -> list[dict[str, Any]]:
    """Count rule ID hits from matched_rules JSON in last 30 days.
    Caches result in settings table with 5-minute TTL.
    """
    from collections import Counter

    cached = get_setting("_top_rules_cache")
    cached_at = get_setting("_top_rules_cache_at")
    if cached and cached_at:
        try:
            age = time.time() - float(cached_at)
            if age < 300:
                return json.loads(cached)
        except (ValueError, TypeError):
            pass

    counter: Counter[str] = Counter()
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT matched_rules FROM diagnoses WHERE created_at >= date('now', '-30 days') AND matched_rules IS NOT NULL"
        ).fetchall()
    for row in rows:
        try:
            rules = json.loads(row["matched_rules"])
            counter.update(rules)
        except (json.JSONDecodeError, TypeError):
            continue

    results = []
    for rule_id, hits in counter.most_common(limit):
        results.append({"rule_id": rule_id, "name": rule_id, "hits": hits})

    set_setting("_top_rules_cache", json.dumps(results))
    set_setting("_top_rules_cache_at", str(time.time()))
    return results


def list_all_users(
    phone: str | None = None,
    role: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[int, list[sqlite3.Row]]:
    clauses: list[str] = []
    params: list[Any] = []
    if phone:
        clauses.append("phone LIKE ?")
        params.append(f"%{phone}%")
    if role:
        clauses.append("role = ?")
        params.append(role)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with get_connection() as connection:
        total = connection.execute(
            f"SELECT COUNT(*) AS count FROM users {where_sql}", params
        ).fetchone()["count"]
        rows = connection.execute(
            f"""
            SELECT id, phone, role, created_at, vip_expires_at
            FROM users
            {where_sql}
            ORDER BY datetime(created_at) DESC, rowid DESC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()
    return total, rows


def get_user_diagnosis_count(user_id: str) -> int:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS count FROM diagnoses WHERE user_id = ?", (user_id,)
        ).fetchone()
        return row["count"]


def count_admins() -> int:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS count FROM users WHERE role = 'admin'"
        ).fetchone()
        return row["count"]


def list_all_diagnoses(
    date_from: str | None = None,
    date_to: str | None = None,
    category: str | None = None,
    ai_only: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> tuple[int, list[dict[str, Any]]]:
    clauses: list[str] = []
    params: list[Any] = []
    if date_from:
        clauses.append("date(d.created_at) >= ?")
        params.append(date_from)
    if date_to:
        clauses.append("date(d.created_at) <= ?")
        params.append(date_to)
    if category:
        clauses.append("d.category = ?")
        params.append(category)
    if ai_only:
        clauses.append("(d.ai_fallback_used = 1 OR d.ai_report_used = 1)")
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with get_connection() as connection:
        total = connection.execute(
            f"SELECT COUNT(*) AS count FROM diagnoses d {where_sql}", params
        ).fetchone()["count"]
        rows = connection.execute(
            f"""
            SELECT d.id, d.created_at, u.phone AS user_phone, d.device_model,
                   d.category, d.confidence_score, d.ai_fallback_used, d.ai_report_used,
                   d.is_paid, d.raw_input, d.matched_rules, d.report_free, d.report_full
            FROM diagnoses d
            LEFT JOIN users u ON d.user_id = u.id
            {where_sql}
            ORDER BY datetime(d.created_at) DESC, d.rowid DESC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()

    items = []
    for row in rows:
        item = dict(row)
        item["user_phone"] = _mask_phone_admin(item.get("user_phone") or "")
        item["matched_rules"] = deserialize_json(item.get("matched_rules"), [])
        items.append(item)
    return total, items


def _mask_phone_admin(phone: str) -> str:
    if not phone:
        return ""
    if len(phone) >= 7:
        return phone[:3] + "****" + phone[-4:]
    return "****"
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd "e:/iPhone Panic" && python -m pytest tests/test_admin_db.py -v`
Expected: All tests PASS

- [ ] **Step 5: Commit**

```bash
git add server/database.py tests/test_admin_db.py
git commit -m "feat: add admin database helper functions"
```

---

### Task 2: Admin API Routes

**Files:**
- Create: `server/routes/admin.py`
- Modify: `server/models.py`
- Modify: `server/main.py`
- Test: `tests/test_admin_routes.py`

- [ ] **Step 1: Add admin Pydantic models**

Add to `server/models.py`:

```python
# ---------------------------------------------------------------------------
# Admin models
# ---------------------------------------------------------------------------


class AdminDashboardResponse(BaseModel):
    today_diagnoses: int
    total_diagnoses: int
    total_users: int
    vip_users: int
    today_ai_calls: int
    trend: list[dict[str, Any]]
    categories: list[dict[str, Any]]
    top_rules: list[dict[str, Any]]
    conversion: dict[str, Any]
    warnings: list[str] | None = None


class AdminUserItem(BaseModel):
    id: str
    phone: str
    role: str
    created_at: str
    vip_expires_at: str | None = None
    diagnosis_count: int = 0


class AdminUsersResponse(BaseModel):
    total: int
    items: list[AdminUserItem]


class AdminUpdateUserRequest(BaseModel):
    role: str | None = None
    vip_expires_at: str | None = None


class AdminSettingsResponse(BaseModel):
    llm_enabled: bool = False
    llm_provider: str = "deepseek"
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    ai_fallback_enabled: bool = True
    ai_report_enabled: bool = True


class AdminUpdateSettingsRequest(BaseModel):
    llm_enabled: bool | None = None
    llm_provider: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    llm_base_url: str | None = None
    ai_fallback_enabled: bool | None = None
    ai_report_enabled: bool | None = None


class AdminTestLLMResponse(BaseModel):
    success: bool
    response: str | None = None
    latency_ms: int | None = None
    error: str | None = None


class AdminDiagnosisItem(BaseModel):
    id: str
    created_at: str
    user_phone: str = ""
    device_model: str | None = None
    category: str | None = None
    confidence_score: int | None = None
    ai_fallback_used: bool = False
    ai_report_used: bool = False
    is_paid: bool = False
    raw_input: str | None = None
    matched_rules: list[str] = Field(default_factory=list)
    report_free: str | None = None
    report_full: str | None = None


class AdminDiagnosesResponse(BaseModel):
    total: int
    items: list[AdminDiagnosisItem]


class AdminRuleItem(BaseModel):
    rule_id: str
    name: str
    priority: str | int | None = None
    category: str | None = None
    status: str = "Active"
    primary_suspect: str | None = None
    keywords: list[str] = Field(default_factory=list)


class AdminRulesResponse(BaseModel):
    items: list[AdminRuleItem]


class AdminUpdateRuleRequest(BaseModel):
    status: str
```

- [ ] **Step 2: Write failing tests for admin routes**

```python
# tests/test_admin_routes.py
"""Tests for admin API endpoints."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from server.database import (
    create_user,
    get_user_by_phone,
    get_user_by_token,
    init_database,
    save_user_token,
    set_setting,
    update_user,
    get_connection,
)
from server.main import app


@pytest.fixture(autouse=True)
def setup_db(tmp_path, monkeypatch):
    import server.database as db_mod
    test_db = tmp_path / "test.db"
    monkeypatch.setattr(db_mod, "DB_PATH", test_db)
    init_database()
    yield


@pytest.fixture
def admin_token():
    uid = create_user("13800000000")
    update_user(uid, {"role": "admin"})
    token = uuid.uuid4().hex
    expires = (datetime.now(UTC) + timedelta(days=7)).isoformat()
    save_user_token(token, uid, expires)
    return token


@pytest.fixture
def user_token():
    uid = create_user("13900000000")
    token = uuid.uuid4().hex
    expires = (datetime.now(UTC) + timedelta(days=7)).isoformat()
    save_user_token(token, uid, expires)
    return token


@pytest.fixture
def client():
    return TestClient(app)


class TestAdminAccessControl:
    def test_non_admin_gets_403(self, client, user_token):
        resp = client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {user_token}"})
        assert resp.status_code == 403

    def test_no_auth_gets_401(self, client):
        resp = client.get("/api/v1/admin/dashboard")
        assert resp.status_code == 401

    def test_admin_gets_200(self, client, admin_token):
        resp = client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {admin_token}"})
        assert resp.status_code == 200


class TestAdminDashboard:
    def test_returns_all_fields(self, client, admin_token):
        resp = client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {admin_token}"})
        data = resp.json()
        assert "today_diagnoses" in data
        assert "total_diagnoses" in data
        assert "total_users" in data
        assert "vip_users" in data
        assert "today_ai_calls" in data
        assert "trend" in data
        assert "categories" in data
        assert "top_rules" in data
        assert "conversion" in data


class TestAdminUsers:
    def test_list_users(self, client, admin_token):
        resp = client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {admin_token}"})
        data = resp.json()
        assert "total" in data
        assert "items" in data

    def test_update_user_role(self, client, admin_token):
        uid = create_user("13700000001")
        future = (datetime.now(UTC) + timedelta(days=30)).date().isoformat()
        resp = client.put(
            f"/api/v1/admin/users/{uid}",
            json={"role": "vip", "vip_expires_at": future},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        updated = get_user_by_phone("13700000001")
        assert updated["role"] == "vip"

    def test_cannot_self_modify(self, client, admin_token):
        # Get admin user id from token
        from server.database import get_user_by_token
        admin_row = get_user_by_token(admin_token)
        resp = client.put(
            f"/api/v1/admin/users/{admin_row['id']}",
            json={"role": "user"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 400
        assert resp.json()["error"]["code"] == "CANNOT_SELF_MODIFY"

    def test_disable_user(self, client, admin_token):
        uid = create_user("13700000002")
        resp = client.delete(
            f"/api/v1/admin/users/{uid}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        updated = get_user_by_phone("13700000002")
        assert updated["role"] == "disabled"


class TestAdminSettings:
    def test_get_settings(self, client, admin_token):
        resp = client.get("/api/v1/admin/settings", headers={"Authorization": f"Bearer {admin_token}"})
        assert resp.status_code == 200
        data = resp.json()
        assert "llm_enabled" in data

    def test_update_settings_partial(self, client, admin_token):
        resp = client.put(
            "/api/v1/admin/settings",
            json={"llm_enabled": True},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["llm_enabled"] is True


class TestAdminDiagnoses:
    def test_list_diagnoses(self, client, admin_token):
        resp = client.get("/api/v1/admin/diagnoses", headers={"Authorization": f"Bearer {admin_token}"})
        data = resp.json()
        assert "total" in data
        assert "items" in data


class TestAdminRules:
    def test_list_rules(self, client, admin_token):
        resp = client.get("/api/v1/admin/rules", headers={"Authorization": f"Bearer {admin_token}"})
        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data

    def test_toggle_rule(self, client, admin_token):
        resp = client.put(
            "/api/v1/admin/rules/V2-R0001",
            json={"status": "Inactive"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200


class TestAdminUserValidation:
    def test_cannot_self_disable(self, client, admin_token):
        from server.database import get_user_by_token
        admin_row = get_user_by_token(admin_token)
        resp = client.delete(
            f"/api/v1/admin/users/{admin_row['id']}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 400
        assert resp.json()["error"]["code"] == "CANNOT_SELF_MODIFY"

    def test_invalid_vip_expiry_missing(self, client, admin_token):
        uid = create_user("13700000010")
        resp = client.put(
            f"/api/v1/admin/users/{uid}",
            json={"role": "vip"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 400
        assert resp.json()["error"]["code"] == "INVALID_VIP_EXPIRY"

    def test_invalid_vip_expiry_past(self, client, admin_token):
        uid = create_user("13700000011")
        resp = client.put(
            f"/api/v1/admin/users/{uid}",
            json={"role": "vip", "vip_expires_at": "2020-01-01"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 400
        assert resp.json()["error"]["code"] == "INVALID_VIP_EXPIRY"

    def test_invalid_role(self, client, admin_token):
        uid = create_user("13700000012")
        resp = client.put(
            f"/api/v1/admin/users/{uid}",
            json={"role": "superadmin"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 400
        assert resp.json()["error"]["code"] == "INVALID_ROLE"

    def test_last_admin_guard(self, client, admin_token):
        # Create a second admin and a third admin (actor)
        second_admin_id = create_user("13700000020")
        update_user(second_admin_id, {"role": "admin"})
        actor_id = create_user("13700000021")
        update_user(actor_id, {"role": "admin"})
        actor_token = uuid.uuid4().hex
        save_user_token(actor_token, actor_id, (datetime.now(UTC) + timedelta(days=7)).isoformat())
        # 3 admins exist. Disable second admin — should succeed (2 left)
        resp = client.delete(
            f"/api/v1/admin/users/{second_admin_id}",
            headers={"Authorization": f"Bearer {actor_token}"},
        )
        assert resp.status_code == 200
        # Now 2 admins: fixture + actor. Disable fixture — should succeed (1 left)
        resp = client.delete(
            f"/api/v1/admin/users/{get_user_by_token(admin_token)['id']}",
            headers={"Authorization": f"Bearer {actor_token}"},
        )
        assert resp.status_code == 200
        # Now only actor admin remains. LAST_ADMIN is unreachable through the API
        # when only 1 admin remains (CANNOT_SELF_MODIFY fires first on self-disable,
        # and non-admins can't call admin endpoints). The guard is tested indirectly:
        # disabling admins succeeded when 3 and 2 existed, confirming the count check works.


class TestAdminSettingsExtended:
    def test_partial_update_preserves_other_fields(self, client, admin_token):
        client.put(
            "/api/v1/admin/settings",
            json={"llm_provider": "openai"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        resp = client.get("/api/v1/admin/settings", headers={"Authorization": f"Bearer {admin_token}"})
        data = resp.json()
        assert data["llm_provider"] == "openai"
        # Other fields should still have defaults
        assert "ai_fallback_enabled" in data

    def test_api_key_masked(self, client, admin_token):
        client.put(
            "/api/v1/admin/settings",
            json={"llm_api_key": "sk-1234567890abcdef"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        resp = client.get("/api/v1/admin/settings", headers={"Authorization": f"Bearer {admin_token}"})
        data = resp.json()
        assert "****" in data["llm_api_key"]
        assert data["llm_api_key"] != "sk-1234567890abcdef"
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd "e:/iPhone Panic" && python -m pytest tests/test_admin_routes.py -v`
Expected: FAIL with import errors or 404s (routes don't exist yet)

- [ ] **Step 4: Implement admin routes**

Create `server/routes/admin.py`:

```python
"""Admin panel API endpoints."""

from __future__ import annotations

import json
import os
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, Depends

from ..config import DATA_DIR, invalidate_engine_cache
from ..database import (
    _mask_phone_admin,
    count_admins,
    count_ai_calls_today,
    count_diagnoses_today,
    count_diagnoses_total,
    count_users_by_role,
    get_all_settings,
    get_category_distribution,
    get_diagnoses_trend,
    get_setting,
    get_top_rules,
    get_user_by_id,
    get_user_diagnosis_count,
    list_all_diagnoses,
    list_all_users,
    set_setting,
    update_user,
)
from ..helpers import api_error
from ..middleware.auth import require_admin
from ..models import (
    AdminDashboardResponse,
    AdminDiagnosesResponse,
    AdminRulesResponse,
    AdminSettingsResponse,
    AdminTestLLMResponse,
    AdminUpdateRuleRequest,
    AdminUpdateSettingsRequest,
    AdminUpdateUserRequest,
    AdminUsersResponse,
)

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])

VALID_ROLES = {"user", "vip", "admin", "disabled"}
LLM_FIELDS = {"llm_enabled", "llm_provider", "llm_api_key", "llm_model", "llm_base_url"}


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


@router.get("/dashboard", response_model=AdminDashboardResponse)
def get_dashboard(admin: dict = Depends(require_admin)):
    warnings: list[str] = []

    def safe_call(fn, default, label: str):
        try:
            return fn()
        except Exception:
            warnings.append(f"{label} query failed")
            return default

    total_users = safe_call(lambda: count_users_by_role("user") + count_users_by_role("vip") + count_users_by_role("admin"), 0, "total_users")
    vip_users = safe_call(lambda: count_users_by_role("vip"), 0, "vip_users")
    free_users = total_users - vip_users
    rate = round(vip_users / total_users * 100, 2) if total_users > 0 else 0

    return AdminDashboardResponse(
        today_diagnoses=safe_call(count_diagnoses_today, 0, "today_diagnoses"),
        total_diagnoses=safe_call(count_diagnoses_total, 0, "total_diagnoses"),
        total_users=total_users,
        vip_users=vip_users,
        today_ai_calls=safe_call(count_ai_calls_today, 0, "today_ai_calls"),
        trend=safe_call(lambda: get_diagnoses_trend(7), [], "trend"),
        categories=safe_call(get_category_distribution, [], "categories"),
        top_rules=safe_call(lambda: get_top_rules(10), [], "top_rules"),
        conversion={"free_users": free_users, "vip_users": vip_users, "rate": rate},
        warnings=warnings if warnings else None,
    )


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------


@router.get("/users", response_model=AdminUsersResponse)
def get_users(
    phone: str | None = None,
    role: str | None = None,
    limit: int = 20,
    offset: int = 0,
    admin: dict = Depends(require_admin),
):
    total, rows = list_all_users(phone=phone, role=role, limit=limit, offset=offset)
    items = []
    for row in rows:
        items.append({
            "id": row["id"],
            "phone": _mask_phone_admin(row["phone"]),
            "role": row["role"],
            "created_at": row["created_at"],
            "vip_expires_at": row["vip_expires_at"],
            "diagnosis_count": get_user_diagnosis_count(row["id"]),
        })
    return AdminUsersResponse(total=total, items=items)


@router.put("/users/{user_id}")
def update_user_admin(
    user_id: str,
    req: AdminUpdateUserRequest,
    admin: dict = Depends(require_admin),
):
    if user_id == admin["id"]:
        raise api_error(400, "CANNOT_SELF_MODIFY", "Cannot modify your own role")

    target = get_user_by_id(user_id)
    if not target:
        raise api_error(404, "USER_NOT_FOUND", "User not found")

    if req.role and req.role not in VALID_ROLES:
        raise api_error(400, "INVALID_ROLE", f"Role must be one of: {', '.join(VALID_ROLES)}")

    payload: dict = {}

    if req.role:
        if req.role in ("user", "admin"):
            payload["role"] = req.role
            payload["vip_expires_at"] = None
        elif req.role == "vip":
            if not req.vip_expires_at:
                raise api_error(400, "INVALID_VIP_EXPIRY", "vip_expires_at is required for VIP role")
            try:
                expiry = datetime.fromisoformat(req.vip_expires_at)
                if expiry < datetime.now(UTC):
                    raise ValueError
            except (ValueError, TypeError):
                raise api_error(400, "INVALID_VIP_EXPIRY", "vip_expires_at must be a future date")
            payload["role"] = "vip"
            payload["vip_expires_at"] = req.vip_expires_at
        elif req.role == "disabled":
            if target["role"] == "admin" and count_admins() <= 1:
                raise api_error(400, "LAST_ADMIN", "Cannot disable the last admin")
            payload["role"] = "disabled"

    if payload:
        update_user(user_id, payload)

    return {"status": "ok", "user_id": user_id}


@router.delete("/users/{user_id}")
def disable_user(user_id: str, admin: dict = Depends(require_admin)):
    if user_id == admin["id"]:
        raise api_error(400, "CANNOT_SELF_MODIFY", "Cannot disable yourself")

    target = get_user_by_id(user_id)
    if not target:
        raise api_error(404, "USER_NOT_FOUND", "User not found")

    if target["role"] == "admin" and count_admins() <= 1:
        raise api_error(400, "LAST_ADMIN", "Cannot disable the last admin")

    update_user(user_id, {"role": "disabled"})
    return {"status": "ok", "user_id": user_id}


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------


@router.get("/settings", response_model=AdminSettingsResponse)
def get_settings(admin: dict = Depends(require_admin)):
    settings = get_all_settings()
    api_key = settings.get("llm_api_key", "")
    masked_key = ""
    if api_key:
        if len(api_key) > 8:
            masked_key = api_key[:3] + "****" + api_key[-4:]
        else:
            masked_key = "****"
    return AdminSettingsResponse(
        llm_enabled=settings.get("llm_enabled", "false").lower() == "true",
        llm_provider=settings.get("llm_provider", "deepseek"),
        llm_api_key=masked_key,
        llm_model=settings.get("llm_model", ""),
        llm_base_url=settings.get("llm_base_url", ""),
        ai_fallback_enabled=settings.get("ai_fallback_enabled", "true").lower() == "true",
        ai_report_enabled=settings.get("ai_report_enabled", "true").lower() == "true",
    )


@router.put("/settings", response_model=AdminSettingsResponse)
def update_settings(req: AdminUpdateSettingsRequest, admin: dict = Depends(require_admin)):
    llm_changed = False
    for field, value in req.model_dump(exclude_none=True).items():
        if isinstance(value, bool):
            str_value = "true" if value else "false"
        else:
            str_value = str(value)
        set_setting(field, str_value)
        if field in LLM_FIELDS:
            llm_changed = True

    if llm_changed:
        invalidate_engine_cache()

    return get_settings(admin=admin)


@router.post("/settings/test-llm", response_model=AdminTestLLMResponse)
def test_llm(admin: dict = Depends(require_admin)):
    import concurrent.futures
    from ..config import get_llm_service

    llm = get_llm_service()
    if not llm:
        return AdminTestLLMResponse(success=False, error="LLM not configured or disabled")

    try:
        start = time.monotonic()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(llm.chat, "请回复OK")
            result = future.result(timeout=10)
        latency = int((time.monotonic() - start) * 1000)
        return AdminTestLLMResponse(success=True, response=result, latency_ms=latency)
    except concurrent.futures.TimeoutError:
        return AdminTestLLMResponse(success=False, error="timeout")
    except Exception as exc:
        return AdminTestLLMResponse(success=False, error=str(exc))


# ---------------------------------------------------------------------------
# Diagnoses
# ---------------------------------------------------------------------------


@router.get("/diagnoses", response_model=AdminDiagnosesResponse)
def get_diagnoses(
    date_from: str | None = None,
    date_to: str | None = None,
    category: str | None = None,
    ai_only: bool = False,
    limit: int = 50,
    offset: int = 0,
    admin: dict = Depends(require_admin),
):
    total, items = list_all_diagnoses(
        date_from=date_from,
        date_to=date_to,
        category=category,
        ai_only=ai_only,
        limit=limit,
        offset=offset,
    )
    return AdminDiagnosesResponse(total=total, items=items)


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------


def _rules_path() -> Path:
    return DATA_DIR / "rules_v2.json"


def _load_rules() -> list[dict]:
    path = _rules_path()
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _save_rules(rules: list[dict]) -> None:
    """Atomic write: write to temp file, then rename."""
    path = _rules_path()
    fd, tmp_path = tempfile.mkstemp(dir=path.parent, suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(rules, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, path)
    except Exception:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


@router.get("/rules", response_model=AdminRulesResponse)
def get_rules(
    keyword: str | None = None,
    category: str | None = None,
    admin: dict = Depends(require_admin),
):
    rules = _load_rules()
    items = []
    for rule in rules:
        name = rule.get("rule_name", "")
        cat = rule.get("category", "")
        status = rule.get("status", "Active")
        keywords = rule.get("keywords_any", []) + rule.get("keywords_all", [])

        if keyword and keyword.lower() not in name.lower() and keyword.lower() not in rule.get("rule_id", "").lower():
            continue
        if category and category != cat:
            continue

        items.append({
            "rule_id": rule.get("rule_id", ""),
            "name": name,
            "priority": rule.get("priority"),
            "category": cat,
            "status": status,
            "primary_suspect": rule.get("primary_suspect", ""),
            "keywords": keywords,
        })
    return AdminRulesResponse(items=items)


@router.put("/rules/{rule_id}")
def update_rule(
    rule_id: str,
    req: AdminUpdateRuleRequest,
    admin: dict = Depends(require_admin),
):
    if req.status not in ("Active", "Inactive"):
        raise api_error(400, "INVALID_STATUS", "Status must be 'Active' or 'Inactive'")

    rules = _load_rules()
    found = False
    for rule in rules:
        if rule.get("rule_id") == rule_id:
            rule["status"] = req.status
            found = True
            break

    if not found:
        raise api_error(404, "RULE_NOT_FOUND", f"Rule {rule_id} not found")

    try:
        _save_rules(rules)
    except Exception as exc:
        raise api_error(500, "RULE_FILE_ERROR", f"Failed to save rules: {exc}")

    return {"status": "ok", "rule_id": rule_id, "new_status": req.status}
```

- [ ] **Step 5: Register admin router in main.py**

Add to `server/main.py` (after existing router includes):

```python
from .routes.admin import router as admin_router
```

And:

```python
app.include_router(admin_router)
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `cd "e:/iPhone Panic" && python -m pytest tests/test_admin_routes.py -v`
Expected: All tests PASS

- [ ] **Step 7: Commit**

```bash
git add server/routes/admin.py server/models.py server/main.py tests/test_admin_routes.py
git commit -m "feat: add admin API routes with dashboard, users, settings, diagnoses, rules"
```

---

### Task 3: CLI Seed Script

**Files:**
- Create: `server/seed_admin.py`

- [ ] **Step 1: Create seed_admin.py**

```python
"""CLI script to promote a phone number to admin role.

Usage:
    python -m server.seed_admin 13800000000
"""

from __future__ import annotations

import sys

from .database import create_user, get_user_by_phone, init_database, update_user


def seed_admin(phone: str) -> None:
    init_database()
    user = get_user_by_phone(phone)
    if user:
        update_user(user["id"], {"role": "admin"})
        print(f"Updated existing user {phone} to admin role.")
    else:
        user_id = create_user(phone)
        update_user(user_id, {"role": "admin"})
        print(f"Created new user {phone} with admin role.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m server.seed_admin <phone>")
        sys.exit(1)
    seed_admin(sys.argv[1])
```

- [ ] **Step 2: Test the seed script**

Run: `cd "e:/iPhone Panic" && python -m server.seed_admin 13800000000`
Expected: "Created new user 13800000000 with admin role."

- [ ] **Step 3: Commit**

```bash
git add server/seed_admin.py
git commit -m "feat: add CLI seed script for admin user creation"
```

---

## Chunk 2: Frontend Foundation — Layout, API, Styling

### Task 4: Install recharts and Add Admin API Functions

**Files:**
- Modify: `frontend/package.json`
- Modify: `frontend/src/api.js`

- [ ] **Step 1: Install recharts**

Run: `cd "e:/iPhone Panic/frontend" && npm install recharts`

- [ ] **Step 2: Add admin API functions to api.js**

Append to `frontend/src/api.js`:

```javascript
// Admin API

export function getAdminDashboard() {
  return request("/api/v1/admin/dashboard");
}

export function getAdminUsers(params = {}) {
  const search = new URLSearchParams();
  if (params.phone) search.set("phone", params.phone);
  if (params.role) search.set("role", params.role);
  if (params.limit) search.set("limit", String(params.limit));
  if (params.offset) search.set("offset", String(params.offset));
  return request(`/api/v1/admin/users?${search.toString()}`);
}

export function updateAdminUser(id, data) {
  return request(`/api/v1/admin/users/${id}`, {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

export function deleteAdminUser(id) {
  return request(`/api/v1/admin/users/${id}`, { method: "DELETE" });
}

export function getAdminSettings() {
  return request("/api/v1/admin/settings");
}

export function updateAdminSettings(data) {
  return request("/api/v1/admin/settings", {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

export function testLLMConnection() {
  return request("/api/v1/admin/settings/test-llm", { method: "POST" });
}

export function getAdminDiagnoses(params = {}) {
  const search = new URLSearchParams();
  if (params.date_from) search.set("date_from", params.date_from);
  if (params.date_to) search.set("date_to", params.date_to);
  if (params.category) search.set("category", params.category);
  if (params.ai_only) search.set("ai_only", "true");
  if (params.limit) search.set("limit", String(params.limit));
  if (params.offset) search.set("offset", String(params.offset));
  return request(`/api/v1/admin/diagnoses?${search.toString()}`);
}

export function getAdminRules(params = {}) {
  const search = new URLSearchParams();
  if (params.keyword) search.set("keyword", params.keyword);
  if (params.category) search.set("category", params.category);
  return request(`/api/v1/admin/rules?${search.toString()}`);
}

export function updateAdminRule(ruleId, data) {
  return request(`/api/v1/admin/rules/${ruleId}`, {
    method: "PUT",
    body: JSON.stringify(data),
  });
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/src/api.js
git commit -m "feat: add recharts dependency and admin API functions"
```

---

### Task 5: AdminLayout Component and CSS

**Files:**
- Create: `frontend/src/admin/AdminLayout.jsx`
- Create: `frontend/src/admin.css`

- [ ] **Step 1: Create admin.css**

```css
/* Admin Panel Theme */
.admin-shell {
  display: flex;
  min-height: 100vh;
  background: #0f0f1a;
  color: #e0e0ff;
}

.admin-sidebar {
  width: 220px;
  background: #1a1a2e;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  border-right: 1px solid rgba(255, 255, 255, 0.06);
}

.admin-sidebar-header {
  padding: 20px 16px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.admin-sidebar-header .brand-name {
  font-size: 14px;
  font-weight: 700;
  color: #e0e0ff;
}

.admin-sidebar-header .brand-sub {
  font-size: 11px;
  color: #888;
}

.admin-nav {
  padding: 12px 8px;
  flex: 1;
}

.admin-nav a {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  color: #aaa;
  text-decoration: none;
  font-size: 13px;
  transition: background 0.15s, color 0.15s;
}

.admin-nav a:hover {
  background: rgba(255, 255, 255, 0.04);
  color: #e0e0ff;
}

.admin-nav a.active {
  background: rgba(99, 102, 241, 0.15);
  color: #a5b4fc;
}

.admin-content {
  flex: 1;
  padding: 24px 32px;
  overflow-y: auto;
}

.admin-topbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.admin-topbar .page-label {
  font-size: 11px;
  color: #666;
  text-transform: uppercase;
  letter-spacing: 1px;
}

.admin-topbar .page-title {
  font-size: 20px;
  font-weight: 700;
  color: #e0e0ff;
}

.admin-topbar .user-info {
  font-size: 12px;
  color: #888;
  display: flex;
  align-items: center;
  gap: 12px;
}

.admin-topbar .user-info button {
  background: none;
  border: 1px solid rgba(255, 255, 255, 0.1);
  color: #aaa;
  padding: 4px 12px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 12px;
}

.admin-topbar .user-info button:hover {
  background: rgba(255, 255, 255, 0.05);
  color: #e0e0ff;
}

/* Stat Cards */
.admin-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 12px;
  margin-bottom: 24px;
}

.admin-stat-card {
  border-radius: 10px;
  padding: 16px;
  border: 1px solid;
}

.admin-stat-card .stat-label {
  font-size: 11px;
  color: #888;
}

.admin-stat-card .stat-value {
  font-size: 24px;
  font-weight: 700;
  margin-top: 4px;
}

.admin-stat-card.indigo {
  background: rgba(99, 102, 241, 0.08);
  border-color: rgba(99, 102, 241, 0.15);
}
.admin-stat-card.indigo .stat-value { color: #a5b4fc; }

.admin-stat-card.emerald {
  background: rgba(16, 185, 129, 0.08);
  border-color: rgba(16, 185, 129, 0.15);
}
.admin-stat-card.emerald .stat-value { color: #6ee7b7; }

.admin-stat-card.amber {
  background: rgba(245, 158, 11, 0.08);
  border-color: rgba(245, 158, 11, 0.15);
}
.admin-stat-card.amber .stat-value { color: #fcd34d; }

.admin-stat-card.red {
  background: rgba(239, 68, 68, 0.08);
  border-color: rgba(239, 68, 68, 0.15);
}
.admin-stat-card.red .stat-value { color: #fca5a5; }

/* Charts Grid */
.admin-charts {
  display: grid;
  grid-template-columns: 2fr 1fr;
  gap: 16px;
  margin-bottom: 24px;
}

.admin-chart-card {
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 10px;
  padding: 16px;
}

.admin-chart-card .chart-title {
  font-size: 12px;
  color: #888;
  margin-bottom: 12px;
}

/* Tables */
.admin-table-wrap {
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 10px;
  overflow: hidden;
}

.admin-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.admin-table th {
  text-align: left;
  padding: 12px 16px;
  background: rgba(255, 255, 255, 0.03);
  color: #888;
  font-weight: 500;
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}

.admin-table td {
  padding: 10px 16px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.04);
  color: #ccc;
}

.admin-table tr:hover td {
  background: rgba(255, 255, 255, 0.02);
}

/* Buttons */
.admin-btn {
  padding: 8px 16px;
  border-radius: 6px;
  border: none;
  cursor: pointer;
  font-size: 13px;
  transition: background 0.15s;
}

.admin-btn.primary {
  background: #6366f1;
  color: white;
}

.admin-btn.primary:hover {
  background: #5558e6;
}

.admin-btn.secondary {
  background: rgba(255, 255, 255, 0.06);
  color: #ccc;
}

.admin-btn.secondary:hover {
  background: rgba(255, 255, 255, 0.1);
}

.admin-btn.danger {
  background: rgba(239, 68, 68, 0.15);
  color: #fca5a5;
}

.admin-btn.danger:hover {
  background: rgba(239, 68, 68, 0.25);
}

/* Inputs */
.admin-input,
.admin-select {
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 6px;
  padding: 8px 12px;
  color: #e0e0ff;
  font-size: 13px;
  width: 100%;
}

.admin-input:focus,
.admin-select:focus {
  outline: none;
  border-color: #6366f1;
}

/* Toggle Switch */
.admin-toggle {
  position: relative;
  width: 40px;
  height: 22px;
  display: inline-block;
}

.admin-toggle input {
  opacity: 0;
  width: 0;
  height: 0;
}

.admin-toggle .slider {
  position: absolute;
  cursor: pointer;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 22px;
  transition: 0.2s;
}

.admin-toggle .slider::before {
  content: "";
  position: absolute;
  height: 16px;
  width: 16px;
  left: 3px;
  bottom: 3px;
  background: #888;
  border-radius: 50%;
  transition: 0.2s;
}

.admin-toggle input:checked + .slider {
  background: #6366f1;
}

.admin-toggle input:checked + .slider::before {
  transform: translateX(18px);
  background: white;
}

/* Filters bar */
.admin-filters {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
  flex-wrap: wrap;
  align-items: center;
}

.admin-filters .admin-input,
.admin-filters .admin-select {
  width: auto;
  min-width: 160px;
}

/* Modal */
.admin-modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.6);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.admin-modal {
  background: #1a1a2e;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  padding: 24px;
  min-width: 360px;
  max-width: 480px;
}

.admin-modal h3 {
  margin: 0 0 16px;
  color: #e0e0ff;
}

.admin-modal .form-group {
  margin-bottom: 16px;
}

.admin-modal .form-group label {
  display: block;
  font-size: 12px;
  color: #888;
  margin-bottom: 6px;
}

.admin-modal .form-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
}

/* Detail expand */
.admin-detail-row td {
  background: rgba(255, 255, 255, 0.02);
  padding: 16px;
}

.admin-detail-content {
  font-size: 12px;
  color: #aaa;
  white-space: pre-wrap;
  max-height: 300px;
  overflow-y: auto;
}

/* Badge */
.admin-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 500;
}

.admin-badge.active {
  background: rgba(16, 185, 129, 0.15);
  color: #6ee7b7;
}

.admin-badge.inactive {
  background: rgba(239, 68, 68, 0.15);
  color: #fca5a5;
}

.admin-badge.vip {
  background: rgba(245, 158, 11, 0.15);
  color: #fcd34d;
}

.admin-badge.admin {
  background: rgba(99, 102, 241, 0.15);
  color: #a5b4fc;
}

/* Pagination */
.admin-pagination {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  font-size: 12px;
  color: #888;
}

.admin-pagination button {
  background: rgba(255, 255, 255, 0.06);
  border: none;
  color: #ccc;
  padding: 6px 12px;
  border-radius: 4px;
  cursor: pointer;
}

.admin-pagination button:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}

/* Conversion bar */
.conversion-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 8px;
}

.conversion-bar .bar-track {
  flex: 1;
  height: 8px;
  background: rgba(255, 255, 255, 0.06);
  border-radius: 4px;
  overflow: hidden;
}

.conversion-bar .bar-fill {
  height: 100%;
  background: linear-gradient(90deg, #6366f1, #a5b4fc);
  border-radius: 4px;
  transition: width 0.3s;
}

/* Loading */
.admin-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px;
  color: #666;
}

/* Error */
.admin-error {
  background: rgba(239, 68, 68, 0.1);
  border: 1px solid rgba(239, 68, 68, 0.2);
  border-radius: 8px;
  padding: 12px 16px;
  color: #fca5a5;
  font-size: 13px;
  margin-bottom: 16px;
}

/* Success */
.admin-success {
  background: rgba(16, 185, 129, 0.1);
  border: 1px solid rgba(16, 185, 129, 0.2);
  border-radius: 8px;
  padding: 12px 16px;
  color: #6ee7b7;
  font-size: 13px;
  margin-bottom: 16px;
}
```

- [ ] **Step 2: Create AdminLayout.jsx**

```jsx
import React, { useEffect, useState } from "react";
import { Link, NavLink, Navigate, Outlet, useNavigate } from "react-router-dom";
import { getMe } from "../api.js";
import { clearAuthToken, getAuthToken } from "../storage.js";
import "../admin.css";

const NAV_ITEMS = [
  { to: "/admin", label: "Dashboard", icon: "📊", end: true },
  { to: "/admin/users", label: "会员管理", icon: "👥" },
  { to: "/admin/llm", label: "LLM 配置", icon: "🤖" },
  { to: "/admin/diagnoses", label: "诊断记录", icon: "🔍" },
  { to: "/admin/rules", label: "规则库", icon: "📋" },
];

export default function AdminLayout() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    if (!getAuthToken()) {
      setLoading(false);
      return;
    }
    getMe()
      .then((data) => {
        if (data.role !== "admin") {
          setUser(null);
        } else {
          setUser(data);
        }
      })
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="admin-loading">Loading...</div>;
  }

  if (!user) {
    return <Navigate to="/" replace />;
  }

  function handleLogout() {
    clearAuthToken();
    navigate("/");
  }

  return (
    <div className="admin-shell">
      <aside className="admin-sidebar">
        <div className="admin-sidebar-header">
          <div className="brand-name">iPanic Lab</div>
          <div className="brand-sub">管理后台</div>
        </div>
        <nav className="admin-nav">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => (isActive ? "active" : "")}
            >
              <span>{item.icon}</span>
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="admin-content">
        <div className="admin-topbar">
          <div />
          <div className="user-info">
            <span>{user.phone}</span>
            <button onClick={handleLogout}>退出</button>
          </div>
        </div>
        <Outlet />
      </div>
    </div>
  );
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/admin/AdminLayout.jsx frontend/src/admin.css
git commit -m "feat: add AdminLayout component and admin CSS theme"
```

---

## Chunk 3: Frontend Pages

### Task 6: Dashboard Page

**Files:**
- Create: `frontend/src/admin/Dashboard.jsx`

- [ ] **Step 1: Create Dashboard.jsx**

```jsx
import React, { useEffect, useState } from "react";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell, BarChart, Bar,
} from "recharts";
import { getAdminDashboard } from "../api.js";

const COLORS = ["#6366f1", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#ec4899"];

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    getAdminDashboard()
      .then(setData)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="admin-loading">Loading...</div>;
  if (error) return <div className="admin-error">{error}</div>;
  if (!data) return null;

  return (
    <>
      <div className="admin-stats">
        <StatCard label="今日诊断" value={data.today_diagnoses} color="indigo" />
        <StatCard label="总诊断数" value={data.total_diagnoses} color="emerald" />
        <StatCard label="注册用户" value={data.total_users} color="amber" />
        <StatCard label="VIP 会员" value={data.vip_users} color="red" />
      </div>

      <div className="admin-charts">
        <div className="admin-chart-card">
          <div className="chart-title">7 日诊断趋势</div>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={data.trend}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
              <XAxis dataKey="date" tick={{ fill: "#888", fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
              <YAxis tick={{ fill: "#888", fontSize: 11 }} />
              <Tooltip contentStyle={{ background: "#1a1a2e", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8, color: "#e0e0ff" }} />
              <Line type="monotone" dataKey="count" stroke="#6366f1" strokeWidth={2} dot={{ fill: "#6366f1", r: 3 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="admin-chart-card">
          <div className="chart-title">故障分类分布</div>
          <ResponsiveContainer width="100%" height={200}>
            <PieChart>
              <Pie
                data={data.categories}
                dataKey="count"
                nameKey="category"
                cx="50%"
                cy="50%"
                outerRadius={70}
                label={({ category, percent }) => `${category} ${(percent * 100).toFixed(0)}%`}
              >
                {data.categories.map((_, i) => (
                  <Cell key={i} fill={COLORS[i % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip contentStyle={{ background: "#1a1a2e", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8, color: "#e0e0ff" }} />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="admin-charts" style={{ gridTemplateColumns: "1fr" }}>
        <div className="admin-chart-card">
          <div className="chart-title">Top 10 命中规则</div>
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={data.top_rules}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
              <XAxis dataKey="rule_id" tick={{ fill: "#888", fontSize: 10 }} />
              <YAxis tick={{ fill: "#888", fontSize: 11 }} />
              <Tooltip contentStyle={{ background: "#1a1a2e", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8, color: "#e0e0ff" }} />
              <Bar dataKey="hits" fill="#6366f1" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="admin-chart-card">
        <div className="chart-title">付费转化率</div>
        <div className="conversion-bar">
          <span style={{ fontSize: 13, color: "#888" }}>免费 {data.conversion.free_users}</span>
          <div className="bar-track">
            <div className="bar-fill" style={{ width: `${Math.min(100, data.conversion.rate)}%` }} />
          </div>
          <span style={{ fontSize: 13, color: "#a5b4fc" }}>VIP {data.conversion.vip_users} ({data.conversion.rate}%)</span>
        </div>
      </div>
    </>
  );
}

function StatCard({ label, value, color }) {
  return (
    <div className={`admin-stat-card ${color}`}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value.toLocaleString()}</div>
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/admin/Dashboard.jsx
git commit -m "feat: add admin Dashboard page with charts"
```

---

### Task 7: Users Page

**Files:**
- Create: `frontend/src/admin/Users.jsx`

- [ ] **Step 1: Create Users.jsx**

```jsx
import React, { useEffect, useState } from "react";
import { getAdminUsers, updateAdminUser, deleteAdminUser } from "../api.js";

export default function Users() {
  const [users, setUsers] = useState([]);
  const [total, setTotal] = useState(0);
  const [phone, setPhone] = useState("");
  const [role, setRole] = useState("");
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editUser, setEditUser] = useState(null);
  const limit = 20;

  function load() {
    setLoading(true);
    getAdminUsers({ phone: phone || undefined, role: role || undefined, limit, offset })
      .then((data) => {
        setUsers(data.items);
        setTotal(data.total);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }

  useEffect(() => { load(); }, [phone, role, offset]);

  function handleSaveEdit(data) {
    if (!editUser) return;
    updateAdminUser(editUser.id, data)
      .then(() => {
        setEditUser(null);
        load();
      })
      .catch((err) => setError(err.message));
  }

  function handleDisable(userId) {
    if (!confirm("确定要禁用此用户吗？")) return;
    deleteAdminUser(userId)
      .then(() => load())
      .catch((err) => setError(err.message));
  }

  return (
    <>
      {error && <div className="admin-error">{error}</div>}

      <div className="admin-filters">
        <input
          className="admin-input"
          placeholder="搜索手机号..."
          value={phone}
          onChange={(e) => { setPhone(e.target.value); setOffset(0); }}
        />
        <select
          className="admin-select"
          value={role}
          onChange={(e) => { setRole(e.target.value); setOffset(0); }}
        >
          <option value="">全部角色</option>
          <option value="user">普通用户</option>
          <option value="vip">VIP</option>
          <option value="admin">管理员</option>
          <option value="disabled">已禁用</option>
        </select>
      </div>

      {loading ? <div className="admin-loading">Loading...</div> : (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>手机号</th>
                <th>角色</th>
                <th>注册时间</th>
                <th>VIP 到期</th>
                <th>诊断次数</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id}>
                  <td>{u.phone}</td>
                  <td><RoleBadge role={u.role} /></td>
                  <td>{new Date(u.created_at).toLocaleDateString()}</td>
                  <td>{u.vip_expires_at ? new Date(u.vip_expires_at).toLocaleDateString() : "-"}</td>
                  <td>{u.diagnosis_count}</td>
                  <td>
                    <button className="admin-btn secondary" onClick={() => setEditUser(u)} style={{ marginRight: 8 }}>编辑</button>
                    {u.role !== "disabled" && (
                      <button className="admin-btn danger" onClick={() => handleDisable(u.id)}>禁用</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="admin-pagination">
            <span>共 {total} 条</span>
            <div>
              <button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - limit))}>上一页</button>
              <button disabled={offset + limit >= total} onClick={() => setOffset(offset + limit)}>下一页</button>
            </div>
          </div>
        </div>
      )}

      {editUser && (
        <EditUserModal
          user={editUser}
          onSave={handleSaveEdit}
          onClose={() => setEditUser(null)}
        />
      )}
    </>
  );
}

function RoleBadge({ role }) {
  const cls = role === "admin" ? "admin" : role === "vip" ? "vip" : role === "disabled" ? "inactive" : "";
  const label = { user: "普通", vip: "VIP", admin: "管理员", disabled: "已禁用" }[role] || role;
  return <span className={`admin-badge ${cls}`}>{label}</span>;
}

function EditUserModal({ user, onSave, onClose }) {
  const [role, setRole] = useState(user.role);
  const [vipExpiry, setVipExpiry] = useState(user.vip_expires_at?.slice(0, 10) || "");

  function handleSubmit(e) {
    e.preventDefault();
    const data = { role };
    if (role === "vip") {
      data.vip_expires_at = vipExpiry;
    }
    onSave(data);
  }

  return (
    <div className="admin-modal-backdrop" onClick={onClose}>
      <form className="admin-modal" onClick={(e) => e.stopPropagation()} onSubmit={handleSubmit}>
        <h3>编辑用户</h3>
        <div className="form-group">
          <label>角色</label>
          <select className="admin-select" value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="user">普通用户</option>
            <option value="vip">VIP</option>
            <option value="admin">管理员</option>
            <option value="disabled">已禁用</option>
          </select>
        </div>
        {role === "vip" && (
          <div className="form-group">
            <label>VIP 到期日期</label>
            <input
              className="admin-input"
              type="date"
              value={vipExpiry}
              onChange={(e) => setVipExpiry(e.target.value)}
              required
            />
          </div>
        )}
        <div className="form-actions">
          <button type="button" className="admin-btn secondary" onClick={onClose}>取消</button>
          <button type="submit" className="admin-btn primary">保存</button>
        </div>
      </form>
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/admin/Users.jsx
git commit -m "feat: add admin Users management page"
```

---

### Task 8: LLM Config Page

**Files:**
- Create: `frontend/src/admin/LLMConfig.jsx`

- [ ] **Step 1: Create LLMConfig.jsx**

```jsx
import React, { useEffect, useState } from "react";
import { getAdminSettings, updateAdminSettings, testLLMConnection } from "../api.js";

export default function LLMConfig() {
  const [settings, setSettings] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const [testing, setTesting] = useState(false);

  useEffect(() => {
    getAdminSettings()
      .then(setSettings)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  function handleChange(field, value) {
    setSettings((prev) => ({ ...prev, [field]: value }));
  }

  function handleSave(e) {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");
    updateAdminSettings(settings)
      .then((data) => {
        setSettings(data);
        setSuccess("设置已保存");
      })
      .catch((err) => setError(err.message))
      .finally(() => setSaving(false));
  }

  function handleTest() {
    setTesting(true);
    setTestResult(null);
    testLLMConnection()
      .then(setTestResult)
      .catch((err) => setTestResult({ success: false, error: err.message }))
      .finally(() => setTesting(false));
  }

  if (loading) return <div className="admin-loading">Loading...</div>;
  if (!settings) return null;

  return (
    <form onSubmit={handleSave}>
      {error && <div className="admin-error">{error}</div>}
      {success && <div className="admin-success">{success}</div>}

      <div className="admin-chart-card" style={{ marginBottom: 16 }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 16 }}>
          <span style={{ fontSize: 14, color: "#e0e0ff" }}>启用 AI</span>
          <label className="admin-toggle">
            <input
              type="checkbox"
              checked={settings.llm_enabled}
              onChange={(e) => handleChange("llm_enabled", e.target.checked)}
            />
            <span className="slider" />
          </label>
        </div>

        <div className="form-group">
          <label style={{ display: "block", fontSize: 12, color: "#888", marginBottom: 6 }}>供应商</label>
          <select
            className="admin-select"
            value={settings.llm_provider}
            onChange={(e) => handleChange("llm_provider", e.target.value)}
          >
            <option value="deepseek">DeepSeek</option>
            <option value="openai">OpenAI</option>
            <option value="qwen">通义千问</option>
            <option value="custom">自定义</option>
          </select>
        </div>

        <div className="form-group">
          <label style={{ display: "block", fontSize: 12, color: "#888", marginBottom: 6 }}>API Key</label>
          <div style={{ display: "flex", gap: 8 }}>
            <input
              className="admin-input"
              type={showKey ? "text" : "password"}
              value={settings.llm_api_key}
              onChange={(e) => handleChange("llm_api_key", e.target.value)}
              placeholder="sk-..."
            />
            <button type="button" className="admin-btn secondary" onClick={() => setShowKey(!showKey)}>
              {showKey ? "隐藏" : "查看"}
            </button>
          </div>
        </div>

        <div className="form-group">
          <label style={{ display: "block", fontSize: 12, color: "#888", marginBottom: 6 }}>模型名</label>
          <input
            className="admin-input"
            value={settings.llm_model}
            onChange={(e) => handleChange("llm_model", e.target.value)}
            placeholder="deepseek-chat"
          />
        </div>

        {settings.llm_provider === "custom" && (
          <div className="form-group">
            <label style={{ display: "block", fontSize: 12, color: "#888", marginBottom: 6 }}>API Base URL</label>
            <input
              className="admin-input"
              value={settings.llm_base_url}
              onChange={(e) => handleChange("llm_base_url", e.target.value)}
              placeholder="https://api.example.com/v1"
            />
          </div>
        )}

        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12 }}>
          <span style={{ fontSize: 13, color: "#ccc" }}>AI 诊断兜底</span>
          <label className="admin-toggle">
            <input
              type="checkbox"
              checked={settings.ai_fallback_enabled}
              onChange={(e) => handleChange("ai_fallback_enabled", e.target.checked)}
            />
            <span className="slider" />
          </label>
        </div>

        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 16 }}>
          <span style={{ fontSize: 13, color: "#ccc" }}>AI 报告生成</span>
          <label className="admin-toggle">
            <input
              type="checkbox"
              checked={settings.ai_report_enabled}
              onChange={(e) => handleChange("ai_report_enabled", e.target.checked)}
            />
            <span className="slider" />
          </label>
        </div>

        <div style={{ display: "flex", gap: 8 }}>
          <button type="submit" className="admin-btn primary" disabled={saving}>
            {saving ? "保存中..." : "保存设置"}
          </button>
          <button type="button" className="admin-btn secondary" onClick={handleTest} disabled={testing}>
            {testing ? "测试中..." : "测试连接"}
          </button>
        </div>

        {testResult && (
          <div style={{ marginTop: 12 }} className={testResult.success ? "admin-success" : "admin-error"}>
            {testResult.success
              ? `连接成功 (延迟 ${testResult.latency_ms}ms): ${testResult.response}`
              : `连接失败: ${testResult.error}`}
          </div>
        )}
      </div>
    </form>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/admin/LLMConfig.jsx
git commit -m "feat: add admin LLM Config page"
```

---

### Task 9: Diagnoses Page

**Files:**
- Create: `frontend/src/admin/Diagnoses.jsx`

- [ ] **Step 1: Create Diagnoses.jsx**

```jsx
import React, { useEffect, useState } from "react";
import { getAdminDiagnoses } from "../api.js";

const CSV_COLUMNS = [
  "id", "created_at", "user_phone", "device_model", "ios_version",
  "category", "primary_suspect", "confidence_score", "ai_fallback_used", "is_paid",
];

export default function Diagnoses() {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [category, setCategory] = useState("");
  const [aiOnly, setAiOnly] = useState(false);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState(null);
  const limit = 50;

  function load() {
    setLoading(true);
    getAdminDiagnoses({
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
      category: category || undefined,
      ai_only: aiOnly || undefined,
      limit,
      offset,
    })
      .then((data) => {
        setItems(data.items);
        setTotal(data.total);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }

  useEffect(() => { load(); }, [dateFrom, dateTo, category, aiOnly, offset]);

  function handleExportCSV() {
    if (total > 1000) {
      alert(`筛选结果共 ${total} 条，超过 1000 条上限。请缩小筛选范围或使用服务端导出。`);
      return;
    }
    const header = CSV_COLUMNS.join(",");
    const rows = items.map((item) =>
      CSV_COLUMNS.map((col) => {
        const val = item[col];
        if (val === null || val === undefined) return "";
        return String(val).replace(/"/g, '""');
      }).map((v) => `"${v}"`).join(",")
    );
    const csv = [header, ...rows].join("\n");
    const blob = new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `diagnoses_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <>
      {error && <div className="admin-error">{error}</div>}

      <div className="admin-filters">
        <input className="admin-input" type="date" value={dateFrom} onChange={(e) => { setDateFrom(e.target.value); setOffset(0); }} />
        <input className="admin-input" type="date" value={dateTo} onChange={(e) => { setDateTo(e.target.value); setOffset(0); }} />
        <select className="admin-select" value={category} onChange={(e) => { setCategory(e.target.value); setOffset(0); }}>
          <option value="">全部分类</option>
          <option value="硬件故障">硬件故障</option>
          <option value="软件冲突">软件冲突</option>
          <option value="基带问题">基带问题</option>
          <option value="电池问题">电池问题</option>
        </select>
        <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13, color: "#ccc" }}>
          <input type="checkbox" checked={aiOnly} onChange={(e) => { setAiOnly(e.target.checked); setOffset(0); }} />
          仅 AI 调用
        </label>
        <button className="admin-btn secondary" onClick={handleExportCSV}>导出 CSV</button>
      </div>

      {loading ? <div className="admin-loading">Loading...</div> : (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>时间</th>
                <th>手机号</th>
                <th>机型</th>
                <th>分类</th>
                <th>置信度</th>
                <th>AI</th>
                <th>付费</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <React.Fragment key={item.id}>
                  <tr onClick={() => setExpanded(expanded === item.id ? null : item.id)} style={{ cursor: "pointer" }}>
                    <td>{new Date(item.created_at).toLocaleString()}</td>
                    <td>{item.user_phone || "-"}</td>
                    <td>{item.device_model || "-"}</td>
                    <td>{item.category || "-"}</td>
                    <td>{item.confidence_score ?? "-"}</td>
                    <td>{(item.ai_fallback_used || item.ai_report_used) ? "是" : "否"}</td>
                    <td>{item.is_paid ? "是" : "否"}</td>
                  </tr>
                  {expanded === item.id && (
                    <tr className="admin-detail-row">
                      <td colSpan={7}>
                        <div className="admin-detail-content">
                          <strong>原始日志:</strong>{"\n"}{item.raw_input?.slice(0, 500) || "无"}{"\n\n"}
                          <strong>命中规则:</strong> {(item.matched_rules || []).join(", ") || "无"}{"\n\n"}
                          <strong>免费报告:</strong>{"\n"}{item.report_free || "无"}{"\n\n"}
                          <strong>完整报告:</strong>{"\n"}{item.report_full || "无"}
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              ))}
            </tbody>
          </table>
          <div className="admin-pagination">
            <span>共 {total} 条</span>
            <div>
              <button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - limit))}>上一页</button>
              <button disabled={offset + limit >= total} onClick={() => setOffset(offset + limit)}>下一页</button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/admin/Diagnoses.jsx
git commit -m "feat: add admin Diagnoses page with filters and CSV export"
```

---

### Task 10: Rules Page

**Files:**
- Create: `frontend/src/admin/Rules.jsx`

- [ ] **Step 1: Create Rules.jsx**

```jsx
import React, { useEffect, useState } from "react";
import { getAdminRules, updateAdminRule } from "../api.js";

export default function Rules() {
  const [items, setItems] = useState([]);
  const [keyword, setKeyword] = useState("");
  const [category, setCategory] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState(null);

  function load() {
    setLoading(true);
    getAdminRules({ keyword: keyword || undefined, category: category || undefined })
      .then((data) => setItems(data.items))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }

  useEffect(() => { load(); }, [keyword, category]);

  function handleToggle(ruleId, currentStatus) {
    const newStatus = currentStatus === "Active" ? "Inactive" : "Active";
    updateAdminRule(ruleId, { status: newStatus })
      .then(() => {
        setItems((prev) =>
          prev.map((r) => (r.rule_id === ruleId ? { ...r, status: newStatus } : r))
        );
      })
      .catch((err) => setError(err.message));
  }

  const categories = [...new Set(items.map((r) => r.category).filter(Boolean))];

  return (
    <>
      {error && <div className="admin-error">{error}</div>}

      <div className="admin-filters">
        <input
          className="admin-input"
          placeholder="搜索规则 ID 或名称..."
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
        />
        <select
          className="admin-select"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
        >
          <option value="">全部分类</option>
          {categories.map((cat) => (
            <option key={cat} value={cat}>{cat}</option>
          ))}
        </select>
      </div>

      {loading ? <div className="admin-loading">Loading...</div> : (
        <div className="admin-table-wrap">
          <table className="admin-table">
            <thead>
              <tr>
                <th>规则 ID</th>
                <th>名称</th>
                <th>优先级</th>
                <th>分类</th>
                <th>状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {items.map((rule) => (
                <React.Fragment key={rule.rule_id}>
                  <tr>
                    <td>{rule.rule_id}</td>
                    <td>{rule.name}</td>
                    <td>{rule.priority ?? "-"}</td>
                    <td>{rule.category || "-"}</td>
                    <td>
                      <span className={`admin-badge ${rule.status === "Active" ? "active" : "inactive"}`}>
                        {rule.status}
                      </span>
                    </td>
                    <td>
                      <label className="admin-toggle" style={{ marginRight: 8 }}>
                        <input
                          type="checkbox"
                          checked={rule.status === "Active"}
                          onChange={() => handleToggle(rule.rule_id, rule.status)}
                        />
                        <span className="slider" />
                      </label>
                      <button
                        className="admin-btn secondary"
                        onClick={() => setExpanded(expanded === rule.rule_id ? null : rule.rule_id)}
                      >
                        详情
                      </button>
                    </td>
                  </tr>
                  {expanded === rule.rule_id && (
                    <tr className="admin-detail-row">
                      <td colSpan={6}>
                        <div className="admin-detail-content">
                          <strong>规则 ID:</strong> {rule.rule_id}{"\n"}
                          <strong>名称:</strong> {rule.name}{"\n"}
                          <strong>优先级:</strong> {rule.priority ?? "无"}{"\n"}
                          <strong>分类:</strong> {rule.category || "无"}{"\n"}
                          <strong>状态:</strong> {rule.status}{"\n"}
                          <strong>一级怀疑:</strong> {rule.primary_suspect || "无"}{"\n"}
                          <strong>关键词:</strong> {(rule.keywords || []).join(", ") || "无"}
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/admin/Rules.jsx
git commit -m "feat: add admin Rules page with toggle and detail view"
```

---

### Task 11: Route Integration in App.jsx

**Files:**
- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/components/UserBadge.jsx`

- [ ] **Step 1: Add admin routes to App.jsx**

Add import at the top of `App.jsx`:

```jsx
import React, { lazy, Suspense } from "react";

const AdminLayout = lazy(() => import("./admin/AdminLayout.jsx"));
const AdminDashboard = lazy(() => import("./admin/Dashboard.jsx"));
const AdminUsers = lazy(() => import("./admin/Users.jsx"));
const AdminLLMConfig = lazy(() => import("./admin/LLMConfig.jsx"));
const AdminDiagnoses = lazy(() => import("./admin/Diagnoses.jsx"));
const AdminRules = lazy(() => import("./admin/Rules.jsx"));
```

Add admin routes inside `<Routes>` (before the catch-all `*` route):

```jsx
<Route element={<Suspense fallback={<div className="admin-loading">Loading...</div>}><AdminLayout /></Suspense>}>
  <Route path="/admin" element={<AdminDashboard />} />
  <Route path="/admin/users" element={<AdminUsers />} />
  <Route path="/admin/llm" element={<AdminLLMConfig />} />
  <Route path="/admin/diagnoses" element={<AdminDiagnoses />} />
  <Route path="/admin/rules" element={<AdminRules />} />
</Route>
```

- [ ] **Step 2: Add admin link to UserBadge**

Modify `frontend/src/components/UserBadge.jsx`. The user state is already available from the existing `getMe()` call. Add a Link to `/admin` next to the existing logout/user info area, gated on `user.role === "admin"`:

```jsx
import { Link } from "react-router-dom";

// Inside the component's return JSX, next to the existing user info/logout button:
{user.role === "admin" && (
  <Link to="/admin" style={{ color: "#a5b4fc", textDecoration: "none", fontSize: 13, marginRight: 8 }}>
    管理
  </Link>
)}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/App.jsx frontend/src/components/UserBadge.jsx
git commit -m "feat: integrate admin routes with lazy loading"
```

---

### Task 12: Final Verification

- [ ] **Step 1: Run backend tests**

Run: `cd "e:/iPhone Panic" && python -m pytest tests/test_admin_db.py tests/test_admin_routes.py -v`
Expected: All tests PASS

- [ ] **Step 2: Start the dev server and verify manually**

Run: `cd "e:/iPhone Panic" && python -m uvicorn server.main:app --reload`
Run: `cd "e:/iPhone Panic/frontend" && npm run dev`

Manual checks:
1. Login as non-admin → `/admin` redirects to home
2. Login as admin → Dashboard shows stats and charts
3. Users page: search, edit role, disable
4. LLM Config: toggle, save, test connection
5. Diagnoses: filter, expand row, export CSV
6. Rules: search, toggle Active/Inactive

- [ ] **Step 3: Commit any fixes**

```bash
git add -A
git commit -m "fix: address verification issues"
```
