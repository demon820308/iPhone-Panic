"""Minimal API backend tests for QA3 acceptance."""

from __future__ import annotations

import io
import asyncio
import os
import uuid
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from PIL import Image

TEST_DB_PATH = Path(__file__).resolve().parent / "tmp_api_backend.db"
os.environ["IPANIC_DB_PATH"] = str(TEST_DB_PATH)

from server.database import (
    create_user,
    get_diagnosis,
    init_database,
    row_to_diagnosis_dict,
    save_user_token,
    update_diagnosis,
)
from server.main import app
from server.services import ocr_service

SAMPLE_PANIC = """Incident Identifier: QA3-001
Hardware Model: iPhone14,2
OS Version: iPhone OS 17.0 (21A329)
panicString: userspace watchdog timeout: thermalmonitord
Missing sensor(s): PRS0
service returned not alive
180 seconds since last successful checkin"""
SAMPLE_OCR_JSON_PANIC = """{"build":"iPhone OS 15.1.1 (19B81)","product":"iPhone14,3","panicString":"DCP PANIC - iomfb","kernel":"xnu-8019.42.4~1/RELEASE_ARM64_T8101","bug_type":"210"}"""
USER_TOKEN = "qa3-user-token"


def _make_test_image() -> bytes:
    image = Image.new("RGB", (320, 120), color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _reset_db() -> None:
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    init_database()


def _set_diagnosis_flags(
    diagnosis_id: str,
    *,
    is_paid: bool | None = None,
    user_token: str | None = None,
) -> None:
    diagnosis = get_diagnosis(diagnosis_id)
    assert diagnosis is not None
    payload = row_to_diagnosis_dict(diagnosis)
    if is_paid is not None:
        payload["is_paid"] = is_paid
    if user_token is not None:
        payload["user_token"] = user_token
    update_diagnosis(diagnosis_id, payload)


def test_app_importable() -> None:
    from server.main import app as imported_app

    assert imported_app is app


def test_openapi_contains_required_paths() -> None:
    _reset_db()
    with TestClient(app) as client:
        resp = client.get("/openapi.json")
        assert resp.status_code == 200
        paths = resp.json()["paths"]
        required_paths = {
            "/api/v1/diagnose",
            "/api/v1/diagnose/image",
            "/api/v1/diagnose/image/jobs",
            "/api/v1/diagnose/image/jobs/{job_id}",
            "/api/v1/diagnose/file",
            "/api/v1/diagnose/{diagnosis_id}/questionnaire",
            "/api/v1/report/{diagnosis_id}",
            "/api/v1/report/{diagnosis_id}/full",
            "/api/v1/report/{diagnosis_id}/tech",
            "/api/v1/report/{diagnosis_id}/feedback",
            "/api/v1/history",
        }
        assert required_paths.issubset(paths)


def test_full_api_flow() -> None:
    _reset_db()

    class FakePaddleOCR:
        def ocr(self, _image_array, cls: bool = True):
            return [
                [
                    [["bbox-1"], ("Incident Identifier: QA3-IMG", 0.93)],
                    [["bbox-2"], ("panicString: userspace watchdog timeout", 0.91)],
                ]
            ]

    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(ocr_service, "_get_paddle_ocr", lambda: FakePaddleOCR())
        with TestClient(app) as client:
            auth_headers = {"X-User-Token": USER_TOKEN}

            resp = client.post("/api/v1/diagnose", json={"raw_text": SAMPLE_PANIC}, headers=auth_headers)
            assert resp.status_code == 200
            diagnose_data = resp.json()
            diagnosis_id = diagnose_data["diagnosis_id"]
            assert diagnose_data["log_type"] == "panic-full"
            assert diagnose_data["parsed_device"] == "iPhone14,2"
            assert isinstance(diagnose_data["matched_keywords"], list)
            assert diagnose_data["ai_fallback_used"] is False
            assert diagnose_data["ai_report_used"] is False

            resp = client.post("/api/v1/diagnose", json={"raw_text": ""})
            assert resp.status_code == 400
            assert resp.json()["error"]["code"] == "INVALID_LOG_FORMAT"

            resp = client.post(
                "/api/v1/diagnose/image",
                files={"image": ("panic.png", _make_test_image(), "image/png")},
                headers=auth_headers,
            )
            assert resp.status_code == 200
            image_data = resp.json()
            assert image_data["ocr_text"].startswith("Incident Identifier: QA3-IMG")
            assert image_data["ocr_warnings"] == []
            assert image_data["ai_fallback_used"] is False
            assert image_data["ai_report_used"] is False

            resp = client.post(
                "/api/v1/diagnose/file",
                files={"file": ("panic.ips", SAMPLE_PANIC.encode("utf-8"), "text/plain")},
                headers=auth_headers,
            )
            assert resp.status_code == 200
            assert resp.json()["ai_fallback_used"] is False
            assert resp.json()["ai_report_used"] is False

            resp = client.post(
                "/api/v1/diagnose/file",
                files={"file": ("panic.txt", SAMPLE_PANIC.encode("utf-8"), "text/plain")},
                headers=auth_headers,
            )
            assert resp.status_code == 200
            assert resp.json()["ai_fallback_used"] is False
            assert resp.json()["ai_report_used"] is False

            resp = client.post(
                "/api/v1/diagnose/file",
                files={"file": ("panic.exe", SAMPLE_PANIC.encode("utf-8"), "application/octet-stream")},
                headers=auth_headers,
            )
            assert resp.status_code == 400
            assert resp.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"

            resp = client.post(
                f"/api/v1/diagnose/{diagnosis_id}/questionnaire",
                json={"answers": {"Q001": True, "Q003": "restarts after charging"}},
            )
            assert resp.status_code == 200
            assert resp.json()["diagnosis_id"] == diagnosis_id

            resp = client.get(f"/api/v1/report/{diagnosis_id}")
            assert resp.status_code == 200
            assert resp.json()["report"]

            resp = client.get(f"/api/v1/report/{diagnosis_id}/full")
            assert resp.status_code == 402
            assert resp.json() == {
                "error": {
                    "code": "PAYMENT_REQUIRED",
                    "message": "Full report requires payment or VIP membership",
                    "details": None,
                }
            }

            _set_diagnosis_flags(diagnosis_id, is_paid=True)

            resp = client.get(f"/api/v1/report/{diagnosis_id}/full")
            assert resp.status_code == 200
            assert resp.json()["report"]

            resp = client.get(f"/api/v1/report/{diagnosis_id}/tech")
            assert resp.status_code == 200
            assert resp.json()["report"]

            resp = client.post(
                f"/api/v1/report/{diagnosis_id}/feedback",
                json={
                    "actual_result": "Replaced charging flex",
                    "recurrence": False,
                    "technician_notes": "Corrosion near connector",
                },
            )
            assert resp.status_code == 200
            assert resp.json()["status"] == "ok"

            resp = client.get("/api/v1/history", headers=auth_headers)
            assert resp.status_code == 200
            history_data = resp.json()
            assert history_data["total"] >= 1
            assert any(item["id"] == diagnosis_id for item in history_data["items"])

            resp = client.get("/docs")
            assert resp.status_code == 200


def test_image_job_progress_flow() -> None:
    _reset_db()

    async def fake_ocr_recognize(image_bytes: bytes, progress_callback=None):
        if progress_callback:
            await progress_callback("ocr_initializing", 25, "Loading OCR model")
        await asyncio.sleep(0.05)
        if progress_callback:
            await progress_callback("ocr_running", 55, "Running OCR recognition")
        await asyncio.sleep(0.05)
        if progress_callback:
            await progress_callback("ocr_text_ready", 70, "OCR text extracted")
        return SAMPLE_PANIC.replace("QA3-001", "QA3-JOB"), 0.95

    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr("server.routes.diagnose.ocr_recognize", fake_ocr_recognize)
        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/diagnose/image/jobs",
                files={"image": ("panic.png", _make_test_image(), "image/png")},
                headers={"X-User-Token": USER_TOKEN},
            )
            assert resp.status_code == 202
            job_data = resp.json()
            assert job_data["job_id"]
            assert job_data["status"] in {"queued", "processing"}

            diagnosis = None
            for _ in range(60):
                poll = client.get(f"/api/v1/diagnose/image/jobs/{job_data['job_id']}")
                assert poll.status_code == 200
                diagnosis = poll.json()
                if diagnosis["status"] == "completed":
                    break
                time.sleep(0.05)

            assert diagnosis is not None
            assert diagnosis["status"] == "completed"
            assert diagnosis["progress"] == 100
            assert diagnosis["diagnosis_id"]
            assert diagnosis["diagnosis"]
            assert diagnosis["diagnosis"]["diagnosis_id"] == diagnosis["diagnosis_id"]
            assert diagnosis["diagnosis"]["ai_fallback_used"] is False
            assert diagnosis["diagnosis"]["ai_report_used"] is False


def test_image_ocr_device_metadata_flows_into_report() -> None:
    _reset_db()

    async def fake_ocr_recognize(image_bytes: bytes, progress_callback=None):
        return SAMPLE_OCR_JSON_PANIC, 0.97

    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr("server.routes.diagnose.ocr_recognize", fake_ocr_recognize)
        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/diagnose/image",
                files={"image": ("panic.png", _make_test_image(), "image/png")},
                headers={"X-User-Token": USER_TOKEN},
            )
            assert resp.status_code == 200
            image_data = resp.json()
            assert image_data["parsed_device"] == "iPhone14,3"
            assert image_data["parsed_ios"] == "iPhone OS 15.1.1 (19B81)"

            diagnosis = row_to_diagnosis_dict(get_diagnosis(image_data["diagnosis_id"]))
            assert diagnosis["device_model"] == "iPhone14,3"
            assert diagnosis["ios_version"] == "iPhone OS 15.1.1 (19B81)"

            report_resp = client.get(f"/api/v1/report/{image_data['diagnosis_id']}")
            assert report_resp.status_code == 200
            report_text = report_resp.json()["report"]
            assert "iPhone14,3" in report_text
            assert "iPhone OS 15.1.1 (19B81)" in report_text


def test_history_requires_token_and_filters_by_user() -> None:
    _reset_db()
    token_a = f"token-a-{uuid.uuid4()}"
    token_b = f"token-b-{uuid.uuid4()}"
    with TestClient(app) as client:
        first_resp = client.post(
            "/api/v1/diagnose",
            json={"raw_text": SAMPLE_PANIC},
            headers={"X-User-Token": token_a},
        )
        assert first_resp.status_code == 200
        first_id = first_resp.json()["diagnosis_id"]

        second_resp = client.post(
            "/api/v1/diagnose",
            json={"raw_text": SAMPLE_PANIC.replace("QA3-001", "QA3-002")},
            headers={"X-User-Token": token_b},
        )
        assert second_resp.status_code == 200
        second_id = second_resp.json()["diagnosis_id"]

        resp = client.get("/api/v1/history")
        assert resp.status_code == 401
        assert resp.json() == {
            "error": {
                "code": "AUTH_REQUIRED",
                "message": "User token is required",
                "details": None,
            }
        }

        resp = client.get("/api/v1/history", headers={"X-User-Token": token_a})
        assert resp.status_code == 200
        history_data = resp.json()
        assert history_data["total"] == 1
        assert [item["id"] for item in history_data["items"]] == [first_id]

        resp = client.get("/api/v1/history", params={"user_token": token_b})
        assert resp.status_code == 200
        history_data = resp.json()
        assert history_data["total"] == 1
        assert [item["id"] for item in history_data["items"]] == [second_id]


def test_history_keeps_guest_records_visible_after_login() -> None:
    _reset_db()
    guest_token = f"guest-token-{uuid.uuid4()}"
    user_id = create_user("13800000001")
    auth_token = uuid.uuid4().hex
    save_user_token(auth_token, user_id, (datetime.now(UTC) + timedelta(days=7)).isoformat())

    with TestClient(app) as client:
        guest_resp = client.post(
            "/api/v1/diagnose",
            json={"raw_text": SAMPLE_PANIC},
            headers={"X-User-Token": guest_token},
        )
        assert guest_resp.status_code == 200
        diagnosis_id = guest_resp.json()["diagnosis_id"]

        resp = client.get(
            "/api/v1/history",
            headers={
                "Authorization": f"Bearer {auth_token}",
                "X-User-Token": guest_token,
            },
        )
        assert resp.status_code == 200
        history_data = resp.json()
        assert any(item["id"] == diagnosis_id for item in history_data["items"])


def test_questionnaire_updates_device_info_and_report_context() -> None:
    _reset_db()

    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/diagnose",
            json={"raw_text": SAMPLE_PANIC.replace("Hardware Model: iPhone14,2", "")},
            headers={"X-User-Token": USER_TOKEN},
        )
        assert resp.status_code == 200
        diagnosis_id = resp.json()["diagnosis_id"]

        resp = client.post(
            f"/api/v1/diagnose/{diagnosis_id}/questionnaire",
            json={
                "answers": {
                    "device_model": "iPhone 11-15",
                    "ios_version": "iOS 17.0",
                    "reboot_pattern": "Random",
                    "repair_history": ["Screen", "Battery"],
                    "multiple_panics": "Yes",
                }
            },
        )
        assert resp.status_code == 200

        row = get_diagnosis(diagnosis_id)
        assert row is not None
        assert row["device_model"] == "iPhone 11-15"
        assert row["ios_version"] == "iPhone OS 17.0 (21A329)"

        _set_diagnosis_flags(diagnosis_id, is_paid=True)

        full_resp = client.get(f"/api/v1/report/{diagnosis_id}/full")
        assert full_resp.status_code == 200
        report_text = full_resp.json()["report"]
        assert "iPhone 11-15" in report_text
        assert "iOS 17.0" in report_text or "iPhone OS 17.0 (21A329)" in report_text
        assert "问诊补充信息" in report_text
        assert "维修历史" in report_text


def test_unhandled_errors_use_generic_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    _reset_db()

    from server.routes import report as report_routes

    def boom(_: str):
        raise RuntimeError("sensitive backend detail")

    monkeypatch.setattr(report_routes, "_require_diagnosis", boom)

    with TestClient(app, raise_server_exceptions=False) as client:
        resp = client.get("/api/v1/report/any-id")

    assert resp.status_code == 500
    assert resp.json() == {
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "Internal server error",
        }
    }
