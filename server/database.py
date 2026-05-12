"""Lightweight SQLite persistence helpers for the API backend."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator

from .config import DB_PATH

DEFAULT_DB_PATH = DB_PATH


def _active_db_path() -> Path:
    env_path = os.getenv("IPANIC_DB_PATH")
    if env_path and DB_PATH == DEFAULT_DB_PATH:
        return Path(env_path)
    return DB_PATH


DIAGNOSES_SCHEMA = """
CREATE TABLE IF NOT EXISTS diagnoses (
    id TEXT PRIMARY KEY,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    raw_input TEXT NOT NULL,
    input_type TEXT NOT NULL,
    ocr_text TEXT,
    log_type TEXT,
    device_model TEXT,
    ios_version TEXT,
    matched_rules TEXT,
    category TEXT,
    primary_suspect TEXT,
    secondary_suspect TEXT,
    confidence_score INTEGER,
    confidence_label TEXT,
    evidence_level TEXT,
    report_free TEXT,
    report_full TEXT,
    report_tech TEXT,
    questionnaire_answers TEXT,
    is_paid INTEGER DEFAULT 0,
    user_token TEXT,
    user_id TEXT,
    ai_fallback_used INTEGER DEFAULT 0,
    ai_report_used INTEGER DEFAULT 0
);
"""

FEEDBACKS_SCHEMA = """
CREATE TABLE IF NOT EXISTS feedbacks (
    id TEXT PRIMARY KEY,
    diagnosis_id TEXT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    actual_result TEXT,
    recurrence INTEGER,
    technician_notes TEXT,
    FOREIGN KEY (diagnosis_id) REFERENCES diagnoses(id)
);
"""

SETTINGS_SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
"""

USERS_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    phone TEXT UNIQUE NOT NULL,
    nickname TEXT DEFAULT '',
    avatar_url TEXT DEFAULT '',
    role TEXT DEFAULT 'user',
    vip_expires_at DATETIME,
    daily_usage_count INTEGER DEFAULT 0,
    last_usage_date TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    last_login_at DATETIME
);
"""

VERIFY_CODES_SCHEMA = """
CREATE TABLE IF NOT EXISTS verify_codes (
    phone TEXT PRIMARY KEY,
    code TEXT NOT NULL,
    expires_at DATETIME NOT NULL,
    attempts INTEGER DEFAULT 0
);
"""

USER_TOKENS_SCHEMA = """
CREATE TABLE IF NOT EXISTS user_tokens (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    expires_at DATETIME NOT NULL
);
"""

OCR_JOBS_SCHEMA = """
CREATE TABLE IF NOT EXISTS ocr_jobs (
    job_id TEXT PRIMARY KEY,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL,
    stage TEXT NOT NULL,
    progress INTEGER DEFAULT 0,
    message TEXT DEFAULT '',
    error TEXT,
    diagnosis_id TEXT,
    diagnosis_payload TEXT,
    input_type TEXT NOT NULL DEFAULT 'image',
    user_token TEXT,
    user_id TEXT
);
"""


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    db_path = _active_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def init_database() -> None:
    with get_connection() as connection:
        connection.execute(DIAGNOSES_SCHEMA)
        connection.execute(FEEDBACKS_SCHEMA)
        connection.execute(SETTINGS_SCHEMA)
        connection.execute(USERS_SCHEMA)
        connection.execute(VERIFY_CODES_SCHEMA)
        connection.execute(USER_TOKENS_SCHEMA)
        connection.execute(OCR_JOBS_SCHEMA)
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(diagnoses)").fetchall()}
        if "user_id" not in columns:
            connection.execute("ALTER TABLE diagnoses ADD COLUMN user_id TEXT")
        if "ai_fallback_used" not in columns:
            connection.execute("ALTER TABLE diagnoses ADD COLUMN ai_fallback_used INTEGER DEFAULT 0")
        if "ai_report_used" not in columns:
            connection.execute("ALTER TABLE diagnoses ADD COLUMN ai_report_used INTEGER DEFAULT 0")


def serialize_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def deserialize_json(value: str | None, fallback: Any) -> Any:
    if not value:
        return fallback
    return json.loads(value)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def is_future_datetime(value: str | None) -> bool:
    parsed = parse_iso_datetime(value)
    return bool(parsed and parsed > datetime.now(UTC))


def create_diagnosis(payload: dict[str, Any]) -> str:
    diagnosis_id = str(uuid.uuid4())
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO diagnoses (
                id, raw_input, input_type, ocr_text, log_type, device_model, ios_version,
                matched_rules, category, primary_suspect, secondary_suspect, confidence_score,
                confidence_label, evidence_level, report_free, report_full, report_tech,
                questionnaire_answers, is_paid, user_token, user_id, ai_fallback_used, ai_report_used
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                diagnosis_id,
                payload["raw_input"],
                payload["input_type"],
                payload.get("ocr_text"),
                payload.get("log_type"),
                payload.get("device_model"),
                payload.get("ios_version"),
                serialize_json(payload.get("matched_rules", [])),
                payload.get("category"),
                payload.get("primary_suspect"),
                payload.get("secondary_suspect"),
                payload.get("confidence_score"),
                payload.get("confidence_label"),
                payload.get("evidence_level"),
                payload.get("report_free"),
                payload.get("report_full"),
                payload.get("report_tech"),
                serialize_json(payload.get("questionnaire_answers", {})),
                int(bool(payload.get("is_paid", False))),
                payload.get("user_token"),
                payload.get("user_id"),
                int(bool(payload.get("ai_fallback_used", False))),
                int(bool(payload.get("ai_report_used", False))),
            ),
        )
    return diagnosis_id


def get_diagnosis(diagnosis_id: str) -> sqlite3.Row | None:
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM diagnoses WHERE id = ?",
            (diagnosis_id,),
        ).fetchone()


def row_to_diagnosis_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "raw_input": row["raw_input"],
        "input_type": row["input_type"],
        "ocr_text": row["ocr_text"],
        "log_type": row["log_type"],
        "device_model": row["device_model"],
        "ios_version": row["ios_version"],
        "matched_rules": deserialize_json(row["matched_rules"], []),
        "category": row["category"],
        "primary_suspect": row["primary_suspect"],
        "secondary_suspect": row["secondary_suspect"],
        "confidence_score": row["confidence_score"],
        "confidence_label": row["confidence_label"],
        "evidence_level": row["evidence_level"],
        "report_free": row["report_free"],
        "report_full": row["report_full"],
        "report_tech": row["report_tech"],
        "questionnaire_answers": deserialize_json(row["questionnaire_answers"], {}),
        "is_paid": bool(row["is_paid"]),
        "user_token": row["user_token"],
        "user_id": row["user_id"] if "user_id" in row.keys() else None,
        "ai_fallback_used": bool(row["ai_fallback_used"]) if row["ai_fallback_used"] is not None else False,
        "ai_report_used": bool(row["ai_report_used"]) if row["ai_report_used"] is not None else False,
    }


def update_diagnosis(diagnosis_id: str, payload: dict[str, Any]) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE diagnoses
            SET log_type = ?, device_model = ?, ios_version = ?, matched_rules = ?, category = ?,
                primary_suspect = ?, secondary_suspect = ?, confidence_score = ?, confidence_label = ?,
                evidence_level = ?, report_free = ?, report_full = ?, report_tech = ?,
                questionnaire_answers = ?, ocr_text = ?, is_paid = ?, user_token = ?, user_id = ?,
                ai_fallback_used = ?, ai_report_used = ?
            WHERE id = ?
            """,
            (
                payload.get("log_type"),
                payload.get("device_model"),
                payload.get("ios_version"),
                serialize_json(payload.get("matched_rules", [])),
                payload.get("category"),
                payload.get("primary_suspect"),
                payload.get("secondary_suspect"),
                payload.get("confidence_score"),
                payload.get("confidence_label"),
                payload.get("evidence_level"),
                payload.get("report_free"),
                payload.get("report_full"),
                payload.get("report_tech"),
                serialize_json(payload.get("questionnaire_answers", {})),
                payload.get("ocr_text"),
                int(bool(payload.get("is_paid", False))),
                payload.get("user_token"),
                payload.get("user_id"),
                int(bool(payload.get("ai_fallback_used", False))),
                int(bool(payload.get("ai_report_used", False))),
                diagnosis_id,
            ),
        )


def create_feedback(
    diagnosis_id: str,
    actual_result: str,
    recurrence: bool | None,
    technician_notes: str | None,
) -> str:
    feedback_id = str(uuid.uuid4())
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO feedbacks (id, diagnosis_id, actual_result, recurrence, technician_notes)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                feedback_id,
                diagnosis_id,
                actual_result,
                None if recurrence is None else int(recurrence),
                technician_notes,
            ),
        )
    return feedback_id


def list_diagnoses(
    user_token: str,
    device_model: str | None,
    category: str | None,
    limit: int,
    offset: int,
    user_id: str | None = None,
    fallback_user_token: str | None = None,
) -> tuple[int, list[sqlite3.Row]]:
    if user_id:
        if fallback_user_token:
            clauses = ["(user_id = ? OR (user_id IS NULL AND user_token = ?))"]
            params = [user_id, fallback_user_token]
        else:
            clauses = ["user_id = ?"]
            params = [user_id]
    else:
        clauses = ["user_token = ?"]
        params = [user_token]
    if device_model:
        clauses.append("device_model LIKE ?")
        params.append(f"%{device_model}%")
    if category:
        clauses.append("category LIKE ?")
        params.append(f"%{category}%")
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with get_connection() as connection:
        total = connection.execute(
            f"SELECT COUNT(*) AS count FROM diagnoses {where_sql}",
            params,
        ).fetchone()["count"]
        rows = connection.execute(
            f"""
            SELECT id, created_at, input_type, device_model, ios_version, category,
                   primary_suspect, confidence_score, confidence_label, evidence_level
            FROM diagnoses
            {where_sql}
            ORDER BY datetime(created_at) DESC, rowid DESC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()
    return total, rows


def get_setting(key: str) -> str | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT value FROM settings WHERE key = ?",
            (key,),
        ).fetchone()
        return row["value"] if row else None


def set_setting(key: str, value: str) -> None:
    with get_connection() as connection:
        connection.execute(
            "INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
            (key, value),
        )


def get_all_settings() -> dict[str, str]:
    with get_connection() as connection:
        rows = connection.execute("SELECT key, value FROM settings").fetchall()
        return {row["key"]: row["value"] for row in rows}


# ---------------------------------------------------------------------------
# User / Auth CRUD
# ---------------------------------------------------------------------------


def create_user(phone: str) -> str:
    user_id = str(uuid.uuid4())
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO users (id, phone) VALUES (?, ?)",
            (user_id, phone),
        )
    return user_id


def get_user_by_phone(phone: str) -> sqlite3.Row | None:
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM users WHERE phone = ?", (phone,)
        ).fetchone()


def get_user_by_id(user_id: str) -> sqlite3.Row | None:
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()


def update_user(user_id: str, payload: dict[str, Any]) -> None:
    fields: list[str] = []
    params: list[Any] = []
    for key in ("nickname", "avatar_url", "role", "vip_expires_at"):
        if key in payload:
            fields.append(f"{key} = ?")
            params.append(payload[key])
    if not fields:
        return
    params.append(user_id)
    with get_connection() as connection:
        connection.execute(
            f"UPDATE users SET {', '.join(fields)} WHERE id = ?",
            params,
        )


def update_user_login(user_id: str) -> None:
    with get_connection() as connection:
        connection.execute(
            "UPDATE users SET last_login_at = CURRENT_TIMESTAMP WHERE id = ?",
            (user_id,),
        )


def save_verify_code(phone: str, code: str, expires_at: str) -> None:
    with get_connection() as connection:
        connection.execute(
            "INSERT OR REPLACE INTO verify_codes (phone, code, expires_at, attempts) VALUES (?, ?, ?, 0)",
            (phone, code, expires_at),
        )


def get_verify_code(phone: str) -> sqlite3.Row | None:
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM verify_codes WHERE phone = ?", (phone,)
        ).fetchone()


def delete_verify_code(phone: str) -> None:
    with get_connection() as connection:
        connection.execute("DELETE FROM verify_codes WHERE phone = ?", (phone,))


def increment_verify_attempts(phone: str) -> None:
    with get_connection() as connection:
        connection.execute(
            "UPDATE verify_codes SET attempts = attempts + 1 WHERE phone = ?",
            (phone,),
        )


def save_user_token(token: str, user_id: str, expires_at: str) -> None:
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO user_tokens (token, user_id, expires_at) VALUES (?, ?, ?)",
            (hash_token(token), user_id, expires_at),
        )


def get_user_by_token(token: str) -> sqlite3.Row | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT u.*, t.expires_at AS token_expires_at FROM users u
            JOIN user_tokens t ON u.id = t.user_id
            WHERE t.token = ? OR t.token = ?
            """,
            (hash_token(token), token),
        ).fetchone()
        if not row:
            return None
        if not is_future_datetime(row["token_expires_at"]):
            connection.execute(
                "DELETE FROM user_tokens WHERE token = ? OR token = ?",
                (hash_token(token), token),
            )
            return None
        return row


def delete_user_token(token: str) -> None:
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM user_tokens WHERE token = ? OR token = ?",
            (hash_token(token), token),
        )


# ---------------------------------------------------------------------------
# OCR job tracking
# ---------------------------------------------------------------------------


def create_ocr_job(payload: dict[str, Any]) -> str:
    import uuid

    job_id = str(uuid.uuid4())
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO ocr_jobs (
                job_id, status, stage, progress, message, error,
                diagnosis_id, diagnosis_payload, input_type, user_token, user_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_id,
                payload.get("status", "queued"),
                payload.get("stage", "queued"),
                int(payload.get("progress", 0) or 0),
                payload.get("message", ""),
                payload.get("error"),
                payload.get("diagnosis_id"),
                payload.get("diagnosis_payload"),
                payload.get("input_type", "image"),
                payload.get("user_token"),
                payload.get("user_id"),
            ),
        )
    return job_id


def update_ocr_job(job_id: str, payload: dict[str, Any]) -> None:
    fields: list[str] = []
    params: list[Any] = []
    for key in (
        "status",
        "stage",
        "progress",
        "message",
        "error",
        "diagnosis_id",
        "diagnosis_payload",
        "input_type",
        "user_token",
        "user_id",
    ):
        if key not in payload:
            continue
        value = payload[key]
        if key == "progress" and value is not None:
            value = int(value)
        fields.append(f"{key} = ?")
        params.append(value)
    if not fields:
        return
    params.append(job_id)
    with get_connection() as connection:
        connection.execute(
            f"UPDATE ocr_jobs SET {', '.join(fields)}, updated_at = CURRENT_TIMESTAMP WHERE job_id = ?",
            params,
        )


def get_ocr_job(job_id: str) -> dict[str, Any] | None:
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM ocr_jobs WHERE job_id = ?", (job_id,)).fetchone()
    if not row:
        return None
    payload = dict(row)
    if payload.get("diagnosis_payload"):
        try:
            payload["diagnosis_payload"] = json.loads(payload["diagnosis_payload"])
        except json.JSONDecodeError:
            payload["diagnosis_payload"] = None
    return payload


def increment_daily_usage(user_id: str, today: str) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE users
            SET daily_usage_count = CASE
                WHEN last_usage_date = ? THEN daily_usage_count + 1
                ELSE 1
            END,
            last_usage_date = ?
            WHERE id = ?
            """,
            (today, today, user_id),
        )


def get_usage_info(user_id: str, today: str) -> tuple[int, str | None]:
    """Return (daily_usage_count, last_usage_date) for a user."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT daily_usage_count, last_usage_date FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if not row:
            return 0, None
        if row["last_usage_date"] != today:
            return 0, today
        return row["daily_usage_count"], row["last_usage_date"]


# ---------------------------------------------------------------------------
# Admin query helpers
# ---------------------------------------------------------------------------


def _mask_phone_admin(phone: str) -> str:
    if not phone:
        return ""
    if len(phone) >= 7:
        return phone[:3] + "****" + phone[-4:]
    return "****"


def count_users_total() -> int:
    with get_connection() as connection:
        row = connection.execute("SELECT COUNT(*) AS count FROM users").fetchone()
        return int(row["count"])


def count_users_by_role(role: str) -> int:
    with get_connection() as connection:
        if role == "vip":
            row = connection.execute(
                "SELECT COUNT(*) AS count FROM users WHERE role = 'vip' AND vip_expires_at > datetime('now')"
            ).fetchone()
        else:
            row = connection.execute(
                "SELECT COUNT(*) AS count FROM users WHERE role = ?",
                (role,),
            ).fetchone()
        return int(row["count"])


def count_admins() -> int:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS count FROM users WHERE role = 'admin'"
        ).fetchone()
        return int(row["count"])


def count_diagnoses_total() -> int:
    with get_connection() as connection:
        row = connection.execute("SELECT COUNT(*) AS count FROM diagnoses").fetchone()
        return int(row["count"])


def count_diagnoses_today() -> int:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS count FROM diagnoses WHERE date(created_at) = date('now')"
        ).fetchone()
        return int(row["count"])


def count_ai_calls_today() -> int:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT COUNT(*) AS count
            FROM diagnoses
            WHERE date(created_at) = date('now')
              AND (ai_fallback_used = 1 OR ai_report_used = 1)
            """
        ).fetchone()
        return int(row["count"])


def get_diagnoses_trend(days: int = 7) -> list[dict[str, Any]]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT date(created_at) AS date, COUNT(*) AS count
            FROM diagnoses
            WHERE date(created_at) >= date('now', ?)
            GROUP BY date(created_at)
            ORDER BY date(created_at)
            """,
            (f"-{max(0, days - 1)} days",),
        ).fetchall()
    return [dict(row) for row in rows]


def get_category_distribution() -> list[dict[str, Any]]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT COALESCE(category, '未分类') AS category, COUNT(*) AS count
            FROM diagnoses
            GROUP BY COALESCE(category, '未分类')
            ORDER BY count DESC, category ASC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def _load_rule_name_map() -> dict[str, str]:
    rules_path = DB_PATH.parents[1] / "data" / "rules_v2.json"
    try:
        with rules_path.open("r", encoding="utf-8") as fh:
            rules = json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    result: dict[str, str] = {}
    for rule in rules:
        rule_id = str(rule.get("rule_id") or "").strip()
        if not rule_id:
            continue
        result[rule_id] = str(rule.get("rule_name") or rule_id)
    return result


def get_top_rules(limit: int = 10) -> list[dict[str, Any]]:
    from collections import Counter

    cache_key = "_admin_top_rules_cache"
    cache_time_key = "_admin_top_rules_cache_at"
    cached = get_setting(cache_key)
    cached_at = get_setting(cache_time_key)
    if cached and cached_at:
        try:
          if time.time() - float(cached_at) < 300:
              payload = json.loads(cached)
              return payload[:limit]
        except (TypeError, ValueError, json.JSONDecodeError):
            pass

    counter: Counter[str] = Counter()
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT matched_rules
            FROM diagnoses
            WHERE created_at >= datetime('now', '-30 days')
              AND matched_rules IS NOT NULL
            """
        ).fetchall()

    for row in rows:
        try:
            rules = json.loads(row["matched_rules"] or "[]")
        except json.JSONDecodeError:
            continue
        if isinstance(rules, list):
            counter.update(str(rule_id) for rule_id in rules if rule_id)

    rule_names = _load_rule_name_map()
    results = [
        {"rule_id": rule_id, "name": rule_names.get(rule_id, rule_id), "hits": hits}
        for rule_id, hits in counter.most_common(limit)
    ]
    set_setting(cache_key, json.dumps(results, ensure_ascii=False))
    set_setting(cache_time_key, str(time.time()))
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
        clauses.append("u.phone LIKE ?")
        params.append(f"%{phone}%")
    if role:
        clauses.append("u.role = ?")
        params.append(role)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT u.id, u.phone, u.role, u.created_at, u.vip_expires_at,
               COUNT(d.id) AS diagnosis_count
        FROM users u
        LEFT JOIN diagnoses d ON d.user_id = u.id
        {where_sql}
        GROUP BY u.id
        ORDER BY datetime(u.created_at) DESC, u.rowid DESC
        LIMIT ? OFFSET ?
    """
    count_query = f"SELECT COUNT(*) AS count FROM users u {where_sql}"
    with get_connection() as connection:
        total = int(connection.execute(count_query, params).fetchone()["count"])
        rows = connection.execute(query, [*params, limit, offset]).fetchall()
    return total, rows


def get_user_diagnosis_count(user_id: str) -> int:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) AS count FROM diagnoses WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        return int(row["count"])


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
        total = int(
            connection.execute(
                f"SELECT COUNT(*) AS count FROM diagnoses d LEFT JOIN users u ON d.user_id = u.id {where_sql}",
                params,
            ).fetchone()["count"]
        )
        rows = connection.execute(
            f"""
            SELECT d.id, d.created_at, COALESCE(u.phone, '') AS user_phone,
                   d.device_model, d.ios_version, d.category, d.primary_suspect,
                   d.confidence_score, d.ai_fallback_used, d.ai_report_used,
                   d.is_paid, d.raw_input, d.matched_rules, d.report_free, d.report_full
            FROM diagnoses d
            LEFT JOIN users u ON d.user_id = u.id
            {where_sql}
            ORDER BY datetime(d.created_at) DESC, d.rowid DESC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()

    items: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["user_phone"] = _mask_phone_admin(item.get("user_phone") or "")
        item["matched_rules"] = deserialize_json(item.get("matched_rules"), [])
        item["ai_fallback_used"] = bool(item.get("ai_fallback_used"))
        item["ai_report_used"] = bool(item.get("ai_report_used"))
        item["is_paid"] = bool(item.get("is_paid"))
        items.append(item)
    return total, items


# Re-declare a few helpers near the end so they use the intended UTF-8
# literals even if earlier localized text was mangled by the terminal.


def get_category_distribution() -> list[dict[str, Any]]:  # type: ignore[redefinition]
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT COALESCE(category, '未分类') AS category, COUNT(*) AS count
            FROM diagnoses
            GROUP BY COALESCE(category, '未分类')
            ORDER BY count DESC, category ASC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def _load_rule_name_map() -> dict[str, str]:  # type: ignore[redefinition]
    rules_path = Path(__file__).resolve().parents[1] / "data" / "rules_v2.json"
    try:
        with rules_path.open("r", encoding="utf-8") as fh:
            rules = json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

    result: dict[str, str] = {}
    for rule in rules:
        rule_id = str(rule.get("rule_id") or "").strip()
        if not rule_id:
            continue
        result[rule_id] = str(rule.get("rule_name") or rule_id)
    return result


def get_top_rules(limit: int = 10) -> list[dict[str, Any]]:  # type: ignore[redefinition]
    from collections import Counter

    cache_key = "_admin_top_rules_cache"
    cache_time_key = "_admin_top_rules_cache_at"
    cached = get_setting(cache_key)
    cached_at = get_setting(cache_time_key)
    if cached and cached_at:
        try:
            if time.time() - float(cached_at) < 300:
                payload = json.loads(cached)
                return payload[:limit]
        except (TypeError, ValueError, json.JSONDecodeError):
            pass

    counter: Counter[str] = Counter()
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT matched_rules
            FROM diagnoses
            WHERE created_at >= datetime('now', '-30 days')
              AND matched_rules IS NOT NULL
            """
        ).fetchall()

    for row in rows:
        try:
            rules = json.loads(row["matched_rules"] or "[]")
        except json.JSONDecodeError:
            continue
        if isinstance(rules, list):
            counter.update(str(rule_id) for rule_id in rules if rule_id)

    rule_names = _load_rule_name_map()
    results = [
        {"rule_id": rule_id, "name": rule_names.get(rule_id, rule_id), "hits": hits}
        for rule_id, hits in counter.most_common(limit)
    ]
    set_setting(cache_key, json.dumps(results, ensure_ascii=False))
    set_setting(cache_time_key, str(time.time()))
    return results
