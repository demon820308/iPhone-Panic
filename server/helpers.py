"""Shared helpers for building API responses and errors."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from engine.device_names import format_device_model
from engine.diagnosis_engine import DiagnosisResult

from .models import ConfidencePayload, DiagnoseResponse, ErrorResponse


def api_error(status_code: int, code: str, message: str, details: dict[str, Any] | None = None) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail=ErrorResponse(error={"code": code, "message": message, "details": details}).model_dump(),
    )


def build_diagnose_payload(
    diagnosis_id: str,
    result: DiagnosisResult,
    *,
    ocr_text: str | None = None,
    ocr_confidence: float | None = None,
    ocr_warnings: list[str] | None = None,
) -> DiagnoseResponse:
    parsed = result.parsed_log
    primary_rule = result.resolved.primary_rule.rule
    suggested_questions = list(primary_rule.get("auto_questions", []))
    keyword_names = [hit.keyword for hit in result.keyword_hits]

    return DiagnoseResponse(
        diagnosis_id=diagnosis_id,
        log_type=parsed.log_type,
        parsed_device=parsed.device_model,
        parsed_ios=parsed.ios_version,
        category=primary_rule.get("category", ""),
        primary_suspect=primary_rule.get("primary_suspect", ""),
        secondary_suspect=primary_rule.get("secondary_suspect", ""),
        confidence=ConfidencePayload(
            score=result.confidence.score,
            label=result.confidence.label,
            evidence_level=result.confidence.evidence_level,
        ),
        matched_keywords=keyword_names,
        matched_rule_id=primary_rule.get("rule_id", ""),
        free_report=result.report.content,
        need_questionnaire=bool(suggested_questions),
        suggested_questions=suggested_questions,
        has_conflict=bool(result.resolved.secondary_rules or result.resolved.conflict_notes),
        ocr_text=ocr_text,
        ocr_confidence=ocr_confidence,
        ocr_warnings=ocr_warnings or [],
        ai_fallback_used=result.ai_fallback_used,
        ai_report_used=result.ai_report_used,
    )


def diagnosis_record_from_result(
    result: DiagnosisResult,
    *,
    raw_input: str,
    input_type: str,
    questionnaire_answers: dict[str, Any] | None = None,
    ocr_text: str | None = None,
) -> dict[str, Any]:
    primary_rule = result.resolved.primary_rule.rule
    questionnaire_answers = questionnaire_answers or {}
    device_model = result.parsed_log.device_model or str(questionnaire_answers.get("device_model") or "").strip() or None
    ios_version = result.parsed_log.ios_version or str(questionnaire_answers.get("ios_version") or "").strip() or None
    full_report = result.report.content
    if result.report.template_type != "user_full_v2":
        full_report = result.report.content
    return {
        "raw_input": raw_input,
        "input_type": input_type,
        "ocr_text": ocr_text,
        "log_type": result.parsed_log.log_type,
        "device_model": device_model,
        "ios_version": ios_version,
        "matched_rules": [match.rule.get("rule_id", "") for match in result.matched_rules],
        "category": primary_rule.get("category", ""),
        "primary_suspect": primary_rule.get("primary_suspect", ""),
        "secondary_suspect": primary_rule.get("secondary_suspect", ""),
        "confidence_score": result.confidence.score,
        "confidence_label": result.confidence.label,
        "evidence_level": result.confidence.evidence_level,
        "report_free": result.report.content,
        "report_full": full_report,
        "report_tech": full_report,
        "questionnaire_answers": questionnaire_answers,
        "is_paid": False,
        "user_token": None,
        "ai_fallback_used": result.ai_fallback_used,
        "ai_report_used": result.ai_report_used,
    }


def format_device_display(value: str | None, *, include_raw: bool = False, fallback: str = "") -> str:
    text = format_device_model(value, include_raw=include_raw)
    return text or fallback
