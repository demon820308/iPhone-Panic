"""OCR integration layer powered by PaddleOCR."""

from __future__ import annotations

import io
from importlib.metadata import PackageNotFoundError, version
from importlib.util import find_spec
from collections.abc import Awaitable, Callable
from typing import Any

import numpy as np
from PIL import Image, UnidentifiedImageError

from .. import config as app_config

ProgressCallback = Callable[[str, int, str], Awaitable[None] | None]

_OCR_INSTANCE: Any | None = None


def ocr_backend() -> str:
    """Return the currently selected OCR backend name."""

    return "paddleocr"


def ocr_status() -> dict[str, object]:
    """Return a small diagnostic snapshot for OCR mode and dependency status."""

    return {
        "backend": ocr_backend(),
        "paddleocr_installed": find_spec("paddleocr") is not None,
        "paddleocr_version": _package_version("paddleocr"),
        "paddlepaddle_version": _package_version("paddlepaddle"),
        "language": app_config.PADDLE_OCR_LANG,
    }


def _package_version(package_name: str) -> str | None:
    try:
        return version(package_name)
    except PackageNotFoundError:
        return None


def _get_paddle_ocr():
    global _OCR_INSTANCE
    if _OCR_INSTANCE is not None:
        return _OCR_INSTANCE
    try:
        from paddleocr import PaddleOCR  # type: ignore
    except ImportError:
        return None
    _OCR_INSTANCE = PaddleOCR(lang=app_config.PADDLE_OCR_LANG)
    return _OCR_INSTANCE


def _extract_text_and_scores(result: object) -> tuple[list[str], list[float]]:
    if isinstance(result, dict):
        nested_result = result.get("res") if "res" in result else result
        if isinstance(nested_result, dict):
            texts = nested_result.get("rec_texts")
            scores = nested_result.get("rec_scores") or nested_result.get("scores") or []
            if isinstance(texts, list) and texts:
                collected_texts = [str(text).strip() for text in texts if str(text).strip()]
                collected_scores: list[float] = []
                if isinstance(scores, list):
                    for idx, text in enumerate(texts):
                        if not str(text).strip():
                            continue
                        score = float(scores[idx]) if idx < len(scores) else 0.0
                        collected_scores.append(score)
                else:
                    collected_scores = [0.0 for _ in collected_texts]
                return collected_texts, collected_scores

    lines: list[str] = []
    scores: list[float] = []
    if not isinstance(result, (list, tuple)):
        return lines, scores

    for block in result or []:
        if isinstance(block, dict):
            nested_texts, nested_scores = _extract_text_and_scores(block)
            lines.extend(nested_texts)
            scores.extend(nested_scores)
            continue

        if not isinstance(block, (list, tuple)):
            continue

        for item in block or []:
            if not isinstance(item, (list, tuple)) or len(item) < 2:
                continue
            text = str(item[1][0]).strip()
            try:
                score = float(item[1][1])
            except (TypeError, ValueError, IndexError):
                score = 0.0
            if text:
                lines.append(text)
                scores.append(score)

    return lines, scores


async def _emit_progress(progress_callback: ProgressCallback | None, stage: str, progress: int, message: str) -> None:
    if progress_callback is None:
        return
    result = progress_callback(stage, progress, message)
    if hasattr(result, "__await__"):
        await result  # type: ignore[func-returns-value]


async def ocr_recognize(
    image_bytes: bytes,
    progress_callback: ProgressCallback | None = None,
) -> tuple[str, float]:
    await _emit_progress(progress_callback, "ocr_initializing", 20, "Loading OCR model")
    ocr = _get_paddle_ocr()
    if ocr is None:
        raise RuntimeError(
            "PaddleOCR is not installed in this environment. Install paddlepaddle and paddleocr "
            "to enable real OCR for English logs."
        )

    if not image_bytes:
        raise RuntimeError("Uploaded image is empty")

    await _emit_progress(progress_callback, "image_decoding", 35, "Decoding uploaded image")
    try:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except UnidentifiedImageError as exc:
        raise RuntimeError("Uploaded file is not a valid image") from exc

    image_array = np.array(image)
    await _emit_progress(progress_callback, "ocr_running", 55, "Running OCR recognition")
    result = ocr.ocr(image_array)
    lines, scores = _extract_text_and_scores(result)

    if not lines:
        raise RuntimeError("PaddleOCR did not extract any text from the image")

    avg_score = sum(scores) / len(scores) if scores else 0.0
    await _emit_progress(progress_callback, "ocr_text_ready", 70, "OCR text extracted")
    return ("\n".join(lines), avg_score)
