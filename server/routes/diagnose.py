"""Diagnosis-related API endpoints."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import APIRouter, Depends, File, Header, UploadFile

from ..config import MAX_FILE_SIZE, MAX_IMAGE_SIZE, get_diagnosis_engine
from ..database import (
    create_diagnosis,
    create_ocr_job,
    get_diagnosis,
    get_ocr_job,
    update_diagnosis,
    update_ocr_job,
)
from ..helpers import api_error, build_diagnose_payload, diagnosis_record_from_result
from ..middleware.auth import get_current_user
from ..models import DiagnoseRequest, DiagnoseResponse, OCRJobResponse, QuestionnaireRequest
from ..services.ocr_service import ocr_recognize
from ..services.usage import check_usage, record_usage

router = APIRouter(prefix="/api/v1", tags=["diagnose"])
ProgressCallback = Callable[[str, int, str], Awaitable[None] | None]


async def _read_upload(upload: UploadFile, max_size: int, code: str) -> bytes:
    content = await upload.read()
    if not content:
        raise api_error(400, "EMPTY_FILE", "Uploaded file is empty")
    if len(content) > max_size:
        raise api_error(413, code, "Uploaded file exceeds size limit")
    return content


async def _emit_progress(progress_callback: ProgressCallback | None, stage: str, progress: int, message: str) -> None:
    if progress_callback is None:
        return
    result = progress_callback(stage, progress, message)
    if hasattr(result, "__await__"):
        await result  # type: ignore[func-returns-value]


async def _run_reports(
    raw_text: str,
    questionnaire_answers: dict | None = None,
    use_ai: bool = True,
    progress_callback: ProgressCallback | None = None,
) -> dict[str, object]:
    engine = get_diagnosis_engine()
    free_result = await engine.diagnose(
        raw_text,
        template_type="free_triage_v2",
        questionnaire=questionnaire_answers,
        use_ai=use_ai,
        progress_callback=progress_callback,
    )
    await _emit_progress(progress_callback, "full_report_generating", 96, "Generating full report")
    full_result = await engine.diagnose(
        raw_text,
        template_type="user_full_v2",
        questionnaire=questionnaire_answers,
        use_ai=use_ai,
    )
    await _emit_progress(progress_callback, "tech_report_generating", 98, "Generating technician report")
    tech_result = await engine.diagnose(
        raw_text,
        template_type="technician_v2",
        questionnaire=questionnaire_answers,
        use_ai=use_ai,
    )
    return {
        "free": free_result,
        "full_report": full_result.report.content,
        "tech_report": tech_result.report.content,
    }


async def _diagnose_image_payload(
    content: bytes,
    *,
    x_user_token: str | None,
    user: dict | None,
    progress_callback: ProgressCallback | None = None,
) -> DiagnoseResponse:
    await _emit_progress(progress_callback, "image_decoding", 15, "Decoding uploaded image")
    try:
        ocr_text, ocr_confidence = await ocr_recognize(content, progress_callback=progress_callback)
    except RuntimeError as exc:
        raise api_error(502, "OCR_FAILED", str(exc)) from exc

    await _emit_progress(progress_callback, "text_processing", 60, "Parsing OCR text and generating diagnosis")
    report_bundle = await _run_reports(ocr_text, use_ai=False, progress_callback=progress_callback)
    result = report_bundle["free"]
    warnings: list[str] = []
    if ocr_confidence < 0.8:
        warnings.append("OCR confidence is low; please verify the extracted panic text.")

    record = diagnosis_record_from_result(
        result,
        raw_input=ocr_text,
        input_type="image",
        questionnaire_answers={},
        ocr_text=ocr_text,
    )
    record["user_token"] = (x_user_token or "").strip() or None
    record["user_id"] = user["id"] if user else None
    record["report_full"] = report_bundle["full_report"]
    record["report_tech"] = report_bundle["tech_report"]
    diagnosis_id = create_diagnosis(record)
    record_usage(user)
    return build_diagnose_payload(
        diagnosis_id,
        result,
        ocr_text=ocr_text,
        ocr_confidence=round(ocr_confidence, 4),
        ocr_warnings=warnings,
    )


@router.post("/diagnose", response_model=DiagnoseResponse)
async def diagnose_text(
    req: DiagnoseRequest,
    x_user_token: str | None = Header(None, alias="X-User-Token"),
    user: dict | None = Depends(get_current_user),
) -> DiagnoseResponse:
    allowed, _used, limit = check_usage(user)
    if not allowed:
        raise api_error(429, "USAGE_LIMIT_EXCEEDED", f"Daily free quota exhausted ({limit}/day), please log in or upgrade")

    raw_text = req.raw_text.strip()
    if not raw_text:
        raise api_error(400, "INVALID_LOG_FORMAT", "raw_text must not be empty")

    report_bundle = await _run_reports(raw_text, use_ai=False)
    result = report_bundle["free"]
    record = diagnosis_record_from_result(
        result,
        raw_input=raw_text,
        input_type="text",
        questionnaire_answers={},
    )
    record["user_token"] = (x_user_token or "").strip() or None
    record["user_id"] = user["id"] if user else None
    record["report_full"] = report_bundle["full_report"]
    record["report_tech"] = report_bundle["tech_report"]
    diagnosis_id = create_diagnosis(record)
    record_usage(user)
    return build_diagnose_payload(diagnosis_id, result)


@router.post("/diagnose/image", response_model=DiagnoseResponse)
async def diagnose_image(
    image: UploadFile = File(...),
    x_user_token: str | None = Header(None, alias="X-User-Token"),
    user: dict | None = Depends(get_current_user),
) -> DiagnoseResponse:
    allowed, _used, limit = check_usage(user)
    if not allowed:
        raise api_error(429, "USAGE_LIMIT_EXCEEDED", f"Daily free quota exhausted ({limit}/day), please log in or upgrade")

    content = await _read_upload(image, MAX_IMAGE_SIZE, "FILE_TOO_LARGE")
    return await _diagnose_image_payload(content, x_user_token=x_user_token, user=user)


async def _run_image_job(job_id: str, content: bytes, x_user_token: str | None, user: dict | None) -> None:
    async def progress(stage: str, progress_value: int, message: str) -> None:
        update_ocr_job(
            job_id,
            {
                "status": "processing",
                "stage": stage,
                "progress": progress_value,
                "message": message,
                "error": None,
            },
        )

    try:
        await progress("image_received", 5, "Image received")
        diagnosis = await _diagnose_image_payload(
            content,
            x_user_token=x_user_token,
            user=user,
            progress_callback=progress,
        )
        update_ocr_job(
            job_id,
            {
                "status": "completed",
                "stage": "completed",
                "progress": 100,
                "message": "Image diagnosis completed",
                "error": None,
                "diagnosis_id": diagnosis.diagnosis_id,
                "diagnosis_payload": json.dumps(diagnosis.model_dump(), ensure_ascii=False),
            },
        )
    except Exception as exc:
        update_ocr_job(
            job_id,
            {
                "status": "failed",
                "stage": "failed",
                "progress": 100,
                "message": "Image diagnosis failed",
                "error": str(exc),
            },
        )


@router.post("/diagnose/image/jobs", response_model=OCRJobResponse, status_code=202)
async def diagnose_image_job(
    image: UploadFile = File(...),
    x_user_token: str | None = Header(None, alias="X-User-Token"),
    user: dict | None = Depends(get_current_user),
) -> OCRJobResponse:
    allowed, _used, limit = check_usage(user)
    if not allowed:
        raise api_error(429, "USAGE_LIMIT_EXCEEDED", "Daily free quota exhausted; please log in or upgrade")

    content = await _read_upload(image, MAX_IMAGE_SIZE, "FILE_TOO_LARGE")
    job_id = create_ocr_job(
        {
            "status": "queued",
            "stage": "queued",
            "progress": 0,
            "message": "Image accepted, starting OCR job",
            "input_type": "image",
            "user_token": (x_user_token or "").strip() or None,
            "user_id": user["id"] if user else None,
        }
    )
    asyncio.create_task(_run_image_job(job_id, content, x_user_token, user))
    return OCRJobResponse(
        job_id=job_id,
        status="queued",
        stage="queued",
        progress=0,
        message="Image accepted, starting OCR job",
    )


@router.get("/diagnose/image/jobs/{job_id}", response_model=OCRJobResponse)
def get_diagnose_image_job(job_id: str) -> OCRJobResponse:
    job = get_ocr_job(job_id)
    if not job:
        raise api_error(404, "OCR_JOB_NOT_FOUND", "OCR job not found")

    diagnosis = None
    if job.get("diagnosis_payload"):
        diagnosis = DiagnoseResponse(**job["diagnosis_payload"])

    return OCRJobResponse(
        job_id=job["job_id"],
        status=job["status"],
        stage=job["stage"],
        progress=int(job.get("progress") or 0),
        message=job.get("message") or "",
        error=job.get("error"),
        diagnosis_id=job.get("diagnosis_id"),
        diagnosis=diagnosis,
        created_at=job.get("created_at"),
        updated_at=job.get("updated_at"),
    )


@router.post("/diagnose/file", response_model=DiagnoseResponse)
async def diagnose_file(
    file: UploadFile = File(...),
    x_user_token: str | None = Header(None, alias="X-User-Token"),
    user: dict | None = Depends(get_current_user),
) -> DiagnoseResponse:
    allowed, _used, limit = check_usage(user)
    if not allowed:
        raise api_error(429, "USAGE_LIMIT_EXCEEDED", "Daily free quota exhausted; please log in or upgrade")

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".ips", ".txt"}:
        raise api_error(400, "UNSUPPORTED_FILE_TYPE", "Only .ips and .txt files are supported")

    content = await _read_upload(file, MAX_FILE_SIZE, "FILE_TOO_LARGE")
    try:
        raw_text = content.decode("utf-8")
    except UnicodeDecodeError:
        raw_text = content.decode("utf-8", errors="ignore")
    raw_text = raw_text.strip()
    if not raw_text:
        raise api_error(400, "INVALID_LOG_FORMAT", "Uploaded file does not contain readable text")

    report_bundle = await _run_reports(raw_text, use_ai=False)
    result = report_bundle["free"]
    record = diagnosis_record_from_result(
        result,
        raw_input=raw_text,
        input_type="file",
        questionnaire_answers={},
    )
    record["user_token"] = (x_user_token or "").strip() or None
    record["user_id"] = user["id"] if user else None
    record["report_full"] = report_bundle["full_report"]
    record["report_tech"] = report_bundle["tech_report"]
    diagnosis_id = create_diagnosis(record)
    record_usage(user)
    return build_diagnose_payload(diagnosis_id, result)


@router.post("/diagnose/{diagnosis_id}/questionnaire", response_model=DiagnoseResponse)
async def submit_questionnaire(diagnosis_id: str, req: QuestionnaireRequest) -> DiagnoseResponse:
    diagnosis = get_diagnosis(diagnosis_id)
    if diagnosis is None:
        raise api_error(404, "DIAGNOSIS_NOT_FOUND", "Diagnosis record not found")

    report_bundle = await _run_reports(diagnosis["raw_input"], req.answers, use_ai=True)
    result = report_bundle["free"]
    record = diagnosis_record_from_result(
        result,
        raw_input=diagnosis["raw_input"],
        input_type=diagnosis["input_type"],
        questionnaire_answers=req.answers,
        ocr_text=diagnosis["ocr_text"],
    )
    record["report_full"] = report_bundle["full_report"]
    record["report_tech"] = report_bundle["tech_report"]
    record["is_paid"] = bool(diagnosis["is_paid"])
    record["user_token"] = diagnosis["user_token"]
    record["user_id"] = diagnosis["user_id"]
    update_diagnosis(diagnosis_id, record)
    return build_diagnose_payload(diagnosis_id, result, ocr_text=diagnosis["ocr_text"])
