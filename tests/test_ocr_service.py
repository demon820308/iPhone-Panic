"""Targeted OCR service tests for the PaddleOCR path."""

from __future__ import annotations

import importlib
import asyncio
import io

import pytest
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient

from server import config as app_config
from server.services import ocr_service


def _make_test_image(text: str) -> bytes:
    image = Image.new("RGB", (480, 160), color="white")
    draw = ImageDraw.Draw(image)
    draw.text((16, 48), text, fill="black")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def test_ocr_language_defaults_to_english_for_logs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("IPANIC_PADDLE_OCR_LANG", raising=False)

    importlib.reload(app_config)

    assert app_config.PADDLE_OCR_LANG == "en"
    assert ocr_service.ocr_status()["language"] == "en"
    assert ocr_service.ocr_backend() == "paddleocr"
    assert ocr_service.ocr_status()["backend"] == "paddleocr"


def test_real_mode_parses_paddleocr_output(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakePaddleOCR:
        def ocr(self, _image_array, cls: bool = True):
            return [
                [
                    [["bbox-1"], ("Alpha", 0.88)],
                    [["bbox-2"], ("Beta", 0.76)],
                ]
            ]

    monkeypatch.setattr(ocr_service, "_get_paddle_ocr", lambda: FakePaddleOCR())

    text, confidence = asyncio.run(ocr_service.ocr_recognize(_make_test_image("Alpha Beta")))

    assert text == "Alpha\nBeta"
    assert confidence == pytest.approx((0.88 + 0.76) / 2)
    assert ocr_service.ocr_backend() == "paddleocr"


def test_missing_dependency_is_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ocr_service, "_get_paddle_ocr", lambda: None)

    with pytest.raises(RuntimeError, match="Install paddlepaddle and paddleocr"):
        asyncio.run(ocr_service.ocr_recognize(_make_test_image("ignored")))


def test_image_upload_route_uses_real_mode_when_ocr_is_available(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakePaddleOCR:
        def ocr(self, _image_array, cls: bool = True):
            return [[
                [["bbox-1"], ("PanicString", 0.95)],
                [["bbox-2"], ("thermalmonitord", 0.93)],
            ]]

    monkeypatch.setattr(ocr_service, "_get_paddle_ocr", lambda: FakePaddleOCR())

    from server.main import app

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/diagnose/image",
            files={"image": ("panic.png", _make_test_image("PanicString thermalmonitord"), "image/png")},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["ocr_text"] == "PanicString\nthermalmonitord"
    assert payload["ocr_confidence"] == pytest.approx(0.94, rel=1e-3)
    assert payload["ocr_warnings"] == []
