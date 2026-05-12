"""Admin API endpoints for the management console."""

from __future__ import annotations

import asyncio
import json
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, Query

from engine.llm_service import LLMService

from ..config import invalidate_engine_cache
from ..database import (
    count_ai_calls_today,
    count_diagnoses_today,
    count_diagnoses_total,
    count_users_by_role,
    count_users_total,
    count_admins,
    get_category_distribution,
    get_connection,
    get_setting,
    get_top_rules,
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
    AdminDiagnosisItem,
    AdminRuleItem,
    AdminRulesResponse,
    AdminSettingsResponse,
    AdminTestLLMResponse,
    AdminUpdateRuleRequest,
    AdminUpdateSettingsRequest,
    AdminUpdateUserRequest,
    AdminUserItem,
    AdminUsersResponse,
)

router = APIRouter(prefix="/api/v1/admin", tags=["admin"], dependencies=[Depends(require_admin)])
RULES_PATH = Path(__file__).resolve().parents[2] / "data" / "rules_v2.json"
VALID_ROLES = {"user", "vip", "admin", "disabled"}
VALID_STATUSES = {"Active", "Inactive"}


def _today_range() -> tuple[datetime, datetime]:
    now = datetime.now(UTC)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return start, now


def _mask_api_key(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "****"
    return value[:4] + "****" + value[-4:]


def _dashboard_trend() -> list[dict[str, object]]:
    today = datetime.now(UTC).date()
    dates = [(today - timedelta(days=offset)).isoformat() for offset in range(6, -1, -1)]
    trend = {date: 0 for date in dates}
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT date(created_at) AS date, COUNT(*) AS count
            FROM diagnoses
            WHERE date(created_at) >= date('now', '-6 days')
            GROUP BY date(created_at)
            """
        ).fetchall()
    for row in rows:
        trend[str(row["date"])] = int(row["count"])
    return [{"date": date, "count": trend[date]} for date in dates]


def _dashboard_categories() -> list[dict[str, object]]:
    items = get_category_distribution()
    return [{"category": item["category"], "count": int(item["count"])} for item in items]


def _build_dashboard_response() -> AdminDashboardResponse:
    warnings: list[str] = []
    try:
        today_diagnoses = count_diagnoses_today()
    except Exception as exc:  # pragma: no cover - defensive aggregation guard
        today_diagnoses = 0
        warnings.append(f"today_diagnoses: {exc}")

    try:
        total_diagnoses = count_diagnoses_total()
    except Exception as exc:  # pragma: no cover - defensive aggregation guard
        total_diagnoses = 0
        warnings.append(f"total_diagnoses: {exc}")

    try:
        total_users = count_users_total()
    except Exception as exc:  # pragma: no cover - defensive aggregation guard
        total_users = 0
        warnings.append(f"total_users: {exc}")

    try:
        vip_users = count_users_by_role("vip")
    except Exception as exc:  # pragma: no cover - defensive aggregation guard
        vip_users = 0
        warnings.append(f"vip_users: {exc}")

    try:
        today_ai_calls = count_ai_calls_today()
    except Exception as exc:  # pragma: no cover - defensive aggregation guard
        today_ai_calls = 0
        warnings.append(f"today_ai_calls: {exc}")

    try:
        trend = _dashboard_trend()
    except Exception as exc:  # pragma: no cover - defensive aggregation guard
        trend = []
        warnings.append(f"trend: {exc}")

    try:
        categories = _dashboard_categories()
    except Exception as exc:  # pragma: no cover - defensive aggregation guard
        categories = []
        warnings.append(f"categories: {exc}")

    try:
        top_rules = get_top_rules(limit=10)
    except Exception as exc:  # pragma: no cover - defensive aggregation guard
        top_rules = []
        warnings.append(f"top_rules: {exc}")

    conversion_rate = round((vip_users / total_users * 100) if total_users else 0, 2)
    return AdminDashboardResponse(
        today_diagnoses=today_diagnoses,
        total_diagnoses=total_diagnoses,
        total_users=total_users,
        vip_users=vip_users,
        today_ai_calls=today_ai_calls,
        trend=trend,
        categories=categories,
        top_rules=top_rules,
        conversion={
            "free_users": max(total_users - vip_users, 0),
            "vip_users": vip_users,
            "rate": conversion_rate,
        },
        warnings=warnings,
    )


def _get_llm_settings_snapshot() -> AdminSettingsResponse:
    api_key = get_setting("llm_api_key") or ""
    return AdminSettingsResponse(
        llm_enabled=(get_setting("llm_enabled") or "false").lower() == "true",
        llm_provider=get_setting("llm_provider") or "deepseek",
        llm_api_key="",
        llm_model=get_setting("llm_model") or "",
        llm_base_url=get_setting("llm_base_url") or "",
        api_key_masked=_mask_api_key(api_key),
    )


def _read_rules() -> list[dict]:
    try:
        with RULES_PATH.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError as exc:
        raise api_error(500, "RULE_FILE_ERROR", "Rule file not found") from exc
    except json.JSONDecodeError as exc:
        raise api_error(500, "RULE_FILE_ERROR", "Rule file is corrupt") from exc
    if not isinstance(data, list):
        raise api_error(500, "RULE_FILE_ERROR", "Rule file has unexpected structure")
    return data


def _write_rules_atomic(rules: list[dict]) -> None:
    RULES_PATH.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False, dir=RULES_PATH.parent) as handle:
        json.dump(rules, handle, ensure_ascii=False, indent=2)
        handle.flush()
        temp_name = handle.name
    Path(temp_name).replace(RULES_PATH)


@router.get("/dashboard", response_model=AdminDashboardResponse)
def get_dashboard(_: dict = Depends(require_admin)) -> AdminDashboardResponse:
    return _build_dashboard_response()


@router.get("/users", response_model=AdminUsersResponse)
def get_users(
    phone: str | None = Query(None),
    role: str | None = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _: dict = Depends(require_admin),
) -> AdminUsersResponse:
    total, rows = list_all_users(phone=phone, role=role, limit=limit, offset=offset)
    items = [
        AdminUserItem(
            id=row["id"],
            phone=row["phone"],
            role=row["role"],
            created_at=str(row["created_at"]),
            vip_expires_at=row["vip_expires_at"],
            diagnosis_count=int(row["diagnosis_count"] or 0),
        )
        for row in rows
    ]
    return AdminUsersResponse(total=total, items=items)


@router.put("/users/{user_id}", response_model=AdminUserItem)
def update_admin_user(
    user_id: str,
    req: AdminUpdateUserRequest,
    admin: dict = Depends(require_admin),
) -> AdminUserItem:
    if user_id == admin["id"]:
        raise api_error(400, "CANNOT_SELF_MODIFY", "Admin cannot modify their own role")
    if not req.role:
        raise api_error(400, "INVALID_ROLE", "role is required")
    if req.role not in VALID_ROLES:
        raise api_error(400, "INVALID_ROLE", "role must be one of user, vip, admin, disabled")

    from ..database import get_user_by_id

    target = get_user_by_id(user_id)
    if not target:
        raise api_error(404, "USER_NOT_FOUND", "User not found")

    current_role = target["role"]
    new_role = req.role
    vip_expires_at = req.vip_expires_at

    if new_role == "vip":
        if not vip_expires_at:
            raise api_error(400, "INVALID_VIP_EXPIRY", "VIP expiry date is required")
        try:
            expiry = datetime.fromisoformat(vip_expires_at)
        except ValueError as exc:
            raise api_error(400, "INVALID_VIP_EXPIRY", "VIP expiry date is invalid") from exc
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=UTC)
        if expiry <= datetime.now(UTC):
            raise api_error(400, "INVALID_VIP_EXPIRY", "VIP expiry date must be in the future")
    else:
        vip_expires_at = None

    if current_role == "admin" and new_role != "admin" and count_admins() <= 1:
        raise api_error(400, "LAST_ADMIN", "Cannot remove the last admin user")

    update_user(user_id, {"role": new_role, "vip_expires_at": vip_expires_at})
    updated = get_user_by_id(user_id)
    return AdminUserItem(
        id=updated["id"],
        phone=updated["phone"],
        role=updated["role"],
        created_at=str(updated["created_at"]),
        vip_expires_at=updated["vip_expires_at"],
        diagnosis_count=get_user_diagnosis_count(user_id),
    )


@router.delete("/users/{user_id}", response_model=AdminUserItem)
def disable_admin_user(
    user_id: str,
    admin: dict = Depends(require_admin),
) -> AdminUserItem:
    if user_id == admin["id"]:
        raise api_error(400, "CANNOT_SELF_MODIFY", "Admin cannot modify their own role")

    from ..database import get_user_by_id

    target = get_user_by_id(user_id)
    if not target:
        raise api_error(404, "USER_NOT_FOUND", "User not found")
    if target["role"] == "admin" and count_admins() <= 1:
        raise api_error(400, "LAST_ADMIN", "Cannot disable the last admin user")

    update_user(user_id, {"role": "disabled", "vip_expires_at": None})
    updated = get_user_by_id(user_id)
    return AdminUserItem(
        id=updated["id"],
        phone=updated["phone"],
        role=updated["role"],
        created_at=str(updated["created_at"]),
        vip_expires_at=updated["vip_expires_at"],
        diagnosis_count=get_user_diagnosis_count(user_id),
    )


@router.get("/settings", response_model=AdminSettingsResponse)
def get_settings(_: dict = Depends(require_admin)) -> AdminSettingsResponse:
    return _get_llm_settings_snapshot()


@router.put("/settings", response_model=AdminSettingsResponse)
def update_settings(
    req: AdminUpdateSettingsRequest,
    _: dict = Depends(require_admin),
) -> AdminSettingsResponse:
    changed = False
    current_provider = get_setting("llm_provider") or "deepseek"
    current_enabled = (get_setting("llm_enabled") or "false").lower() == "true"
    current_model = get_setting("llm_model") or ""
    current_base_url = get_setting("llm_base_url") or ""
    current_api_key = get_setting("llm_api_key") or ""

    if req.llm_provider is not None:
        set_setting("llm_provider", req.llm_provider)
        changed = True
    if req.llm_enabled is not None:
        set_setting("llm_enabled", "true" if req.llm_enabled else "false")
        changed = True
    if req.llm_model is not None:
        set_setting("llm_model", req.llm_model)
        changed = True
    if req.llm_base_url is not None:
        set_setting("llm_base_url", req.llm_base_url)
        changed = True
    if req.llm_api_key is not None:
        set_setting("llm_api_key", req.llm_api_key)
        changed = True

    if changed:
        invalidate_engine_cache()

    api_key = req.llm_api_key if req.llm_api_key is not None else current_api_key
    provider = req.llm_provider if req.llm_provider is not None else current_provider
    enabled = req.llm_enabled if req.llm_enabled is not None else current_enabled
    model = req.llm_model if req.llm_model is not None else current_model
    base_url = req.llm_base_url if req.llm_base_url is not None else current_base_url

    return AdminSettingsResponse(
        llm_enabled=enabled,
        llm_provider=provider,
        llm_api_key="",
        llm_model=model,
        llm_base_url=base_url,
        api_key_masked=_mask_api_key(api_key),
    )


@router.post("/settings/test-llm", response_model=AdminTestLLMResponse)
async def test_llm_connection(_: dict = Depends(require_admin)) -> AdminTestLLMResponse:
    provider = get_setting("llm_provider") or "deepseek"
    api_key = get_setting("llm_api_key") or ""
    model = get_setting("llm_model") or ""
    base_url = get_setting("llm_base_url") or ""
    enabled = (get_setting("llm_enabled") or "false").lower() == "true"
    if not enabled:
        return AdminTestLLMResponse(success=False, error="LLM is disabled")
    if not api_key:
        return AdminTestLLMResponse(success=False, error="No API key configured")

    service = LLMService(provider=provider, api_key=api_key, model=model or "deepseek-chat", base_url=base_url)
    start = time.perf_counter()
    try:
        response = await asyncio.wait_for(service.chat("You are a helpful assistant.", "Reply with OK.", temperature=0.0), timeout=10)
    except asyncio.TimeoutError:
        return AdminTestLLMResponse(success=False, error="timeout")
    except Exception as exc:
        return AdminTestLLMResponse(success=False, error=str(exc))
    latency_ms = int((time.perf_counter() - start) * 1000)
    return AdminTestLLMResponse(success=True, response=response.strip(), latency_ms=latency_ms)


@router.get("/diagnoses", response_model=AdminDiagnosesResponse)
def get_diagnoses(
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    category: str | None = Query(None),
    ai_only: bool = Query(False),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _: dict = Depends(require_admin),
) -> AdminDiagnosesResponse:
    total, items = list_all_diagnoses(
        date_from=date_from,
        date_to=date_to,
        category=category,
        ai_only=ai_only,
        limit=limit,
        offset=offset,
    )
    return AdminDiagnosesResponse(
        total=total,
        items=[AdminDiagnosisItem(**item) for item in items],
    )


def _rule_keywords(rule: dict) -> list[str]:
    keywords: list[str] = []
    for field in ("keywords_all", "keywords_any", "keywords_optional", "keywords_exclude"):
        values = rule.get(field) or []
        if isinstance(values, list):
            keywords.extend(str(value) for value in values if value)
    seen: set[str] = set()
    result: list[str] = []
    for keyword in keywords:
        lowered = keyword.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        result.append(keyword)
    return result


@router.get("/rules", response_model=AdminRulesResponse)
def get_rules(
    keyword: str | None = Query(None),
    category: str | None = Query(None),
    _: dict = Depends(require_admin),
) -> AdminRulesResponse:
    rules = _read_rules()
    keyword_norm = keyword.strip().lower() if keyword else ""
    category_norm = category.strip().lower() if category else ""
    items: list[AdminRuleItem] = []
    for rule in rules:
        rule_id = str(rule.get("rule_id") or "").strip()
        name = str(rule.get("rule_name") or rule_id)
        haystack = " ".join(
            [
                rule_id,
                name,
                str(rule.get("category") or ""),
                str(rule.get("primary_suspect") or ""),
                str(rule.get("secondary_suspect") or ""),
                " ".join(_rule_keywords(rule)),
            ]
        ).lower()
        if keyword_norm and keyword_norm not in haystack:
            continue
        if category_norm and category_norm not in str(rule.get("category") or "").lower():
            continue
        items.append(
            AdminRuleItem(
                rule_id=rule_id,
                name=name,
                priority=rule.get("priority"),
                category=rule.get("category"),
                status=str(rule.get("status") or "Active"),
                primary_suspect=rule.get("primary_suspect"),
                keywords=_rule_keywords(rule),
            )
        )
    return AdminRulesResponse(items=items)


@router.put("/rules/{rule_id}", response_model=AdminRuleItem)
def update_rule(
    rule_id: str,
    req: AdminUpdateRuleRequest,
    _: dict = Depends(require_admin),
) -> AdminRuleItem:
    if req.status not in VALID_STATUSES:
        raise api_error(400, "INVALID_STATUS", "status must be Active or Inactive")

    rules = _read_rules()
    updated_rule: dict | None = None
    for rule in rules:
        if str(rule.get("rule_id")) == rule_id:
            rule["status"] = req.status
            updated_rule = rule
            break

    if updated_rule is None:
        raise api_error(404, "RULE_NOT_FOUND", "Rule not found")

    try:
        _write_rules_atomic(rules)
    except OSError as exc:
        raise api_error(500, "RULE_FILE_ERROR", "Failed to update rule file") from exc

    return AdminRuleItem(
        rule_id=str(updated_rule.get("rule_id") or ""),
        name=str(updated_rule.get("rule_name") or updated_rule.get("rule_id") or ""),
        priority=updated_rule.get("priority"),
        category=updated_rule.get("category"),
        status=str(updated_rule.get("status") or "Active"),
        primary_suspect=updated_rule.get("primary_suspect"),
        keywords=_rule_keywords(updated_rule),
    )
