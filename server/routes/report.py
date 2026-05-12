"""Report-related API endpoints."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends

from engine.log_parser import parse_log
from engine.llm_service import LLMService

from ..database import create_feedback, get_diagnosis, row_to_diagnosis_dict
from ..helpers import api_error, format_device_display
from ..middleware.auth import get_current_user
from ..models import FeedbackRequest, FeedbackResponse, ReportResponse

router = APIRouter(prefix="/api/v1", tags=["report"])


def _require_diagnosis(diagnosis_id: str):
    diagnosis_row = get_diagnosis(diagnosis_id)
    if diagnosis_row is None:
        raise api_error(404, "DIAGNOSIS_NOT_FOUND", "Diagnosis record not found")
    return row_to_diagnosis_dict(diagnosis_row)


def _report_context(diagnosis) -> dict[str, str]:
    questionnaire = diagnosis["questionnaire_answers"] or {}
    parsed = parse_log(diagnosis["raw_input"] or diagnosis["ocr_text"] or "")
    raw_device_model = diagnosis["device_model"] or str(questionnaire.get("device_model") or "").strip() or parsed.device_model
    device_model = format_device_display(raw_device_model, include_raw=True, fallback="暂无数据")
    ios_version = diagnosis["ios_version"] or str(questionnaire.get("ios_version") or "").strip() or parsed.ios_version or "暂无数据"
    kernel_version = parsed.kernel_version or "暂无数据"
    return {
        "device_model_raw": raw_device_model or "",
        "device_model": device_model,
        "ios_version": ios_version,
        "kernel_version": kernel_version,
    }


def _questionnaire_lines(diagnosis) -> list[str]:
    questionnaire = diagnosis["questionnaire_answers"] or {}
    repair_history = questionnaire.get("repair_history") or []
    field_names = {
        "device_model": "机型补充",
        "ios_version": "系统补充",
        "backed_up": "是否已备份",
        "multiple_panics": "是否多次 panic",
        "reboot_pattern": "重启模式",
        "repair_history": "维修历史",
    }

    def format_reboot_pattern(value) -> str:
        items = value if isinstance(value, list) else [value]
        labels = []
        mapping = {
            "Screen on": "while the screen is on",
            "Lock screen": "on the lock screen",
            "Charging": "while charging",
            "Taking photos": "while taking photos",
        }
        for item in items:
            label = mapping.get(str(item).strip(), str(item).strip())
            if label:
                labels.append(label)
        if not labels:
            return ""
        if len(labels) == 1:
            return labels[0]
        if len(labels) == 2:
            return f"{labels[0]} and {labels[1]}"
        return f"{', '.join(labels[:-1])}, and {labels[-1]}"

    def stringify(value) -> str:
        if isinstance(value, list) and value and all(str(item).strip() in {"Screen on", "Lock screen", "Charging", "Taking photos"} for item in value):
            return format_reboot_pattern(value)
        if isinstance(value, list):
            cleaned = [str(item).strip() for item in value if str(item).strip()]
            return ", ".join(cleaned)
        return str(value or "").strip()

    lines: list[str] = []
    for key, value in questionnaire.items():
        if key == "repair_history":
            if isinstance(repair_history, list) and repair_history:
                lines.append(f"- {field_names[key]}：{', '.join(str(item) for item in repair_history)}")
            continue
        text = stringify(value)
        if text:
            lines.append(f"- {field_names.get(key, key)}：{text}")
    return lines


def _strip_follow_up_section(text: str) -> str:
    patterns = [
        r"\n*【六、还需要补充的信息】[\s\S]*?(?=\n【|\Z)",
        r"\n*##\s*问诊补充信息[\s\S]*?(?=\n##\s+|\Z)",
    ]
    cleaned = text
    for pattern in patterns:
        cleaned = re.sub(pattern, "\n", cleaned, flags=re.MULTILINE)
    return cleaned.strip()


def _enrich_report(report: str, diagnosis, include_questionnaire_section: bool = True) -> str:
    text = LLMService._sanitize_llm_output(report or "")
    if not text:
        return text

    context = _report_context(diagnosis)
    questionnaire_lines = _questionnaire_lines(diagnosis)

    replacements = {
        "**设备信息：** 待补充": f"**设备信息：** {context['device_model']} / {context['ios_version']} / {context['kernel_version']}",
        "设备信息：待补充": f"设备信息：{context['device_model']} / {context['ios_version']} / {context['kernel_version']}",
        "| 设备型号 | 暂无数据 |": f"| 设备型号 | {context['device_model']} |",
        "| 设备标识 | 暂无数据 |": f"| 设备标识 | {context['device_model']} |",
        "| 系统版本 | 暂无数据 |": f"| 系统版本 | {context['ios_version']} |",
        "| 内核版本 | 暂无数据 |": f"| 内核版本 | {context['kernel_version']} |",
        "机型：暂无数据": f"机型：{context['device_model']}",
        "系统：暂无数据": f"系统：{context['ios_version']}",
        "系统版本：暂无数据": f"系统版本：{context['ios_version']}",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)

    if include_questionnaire_section and questionnaire_lines:
        supplement_blob = "\n".join(questionnaire_lines)
        if "问诊补充" not in text and "补充信息" not in text and supplement_blob not in text:
            text = f"{text}\n\n## 问诊补充信息\n\n{supplement_blob}"
        elif "暂无补充信息" in text:
            text = text.replace("暂无补充信息。", supplement_blob)
            text = text.replace("暂无补充信息", supplement_blob)

    if not include_questionnaire_section:
        text = _strip_follow_up_section(text)

    return text


@router.get("/report/{diagnosis_id}", response_model=ReportResponse)
def get_report(diagnosis_id: str) -> ReportResponse:
    diagnosis = _require_diagnosis(diagnosis_id)
    return ReportResponse(
        diagnosis_id=diagnosis_id,
        report=_enrich_report(diagnosis["report_free"] or "", diagnosis),
    )


@router.get("/report/{diagnosis_id}/full", response_model=ReportResponse)
async def get_full_report(
    diagnosis_id: str,
    user: dict | None = Depends(get_current_user),
) -> ReportResponse:
    diagnosis = _require_diagnosis(diagnosis_id)
    is_vip = user and user.get("role") in ("vip", "admin")
    if not diagnosis["is_paid"] and not is_vip:
        raise api_error(402, "PAYMENT_REQUIRED", "Full report requires payment or VIP membership")
    return ReportResponse(
        diagnosis_id=diagnosis_id,
        report=_enrich_report(diagnosis["report_full"] or "", diagnosis, include_questionnaire_section=False),
    )


@router.get("/report/{diagnosis_id}/tech", response_model=ReportResponse)
def get_tech_report(diagnosis_id: str) -> ReportResponse:
    diagnosis = _require_diagnosis(diagnosis_id)
    return ReportResponse(
        diagnosis_id=diagnosis_id,
        report=_enrich_report(diagnosis["report_tech"] or "", diagnosis),
    )


@router.post("/report/{diagnosis_id}/feedback", response_model=FeedbackResponse)
def submit_feedback(diagnosis_id: str, req: FeedbackRequest) -> FeedbackResponse:
    _require_diagnosis(diagnosis_id)
    feedback_id = create_feedback(
        diagnosis_id,
        req.actual_result.strip(),
        req.recurrence,
        req.technician_notes,
    )
    return FeedbackResponse(status="ok", feedback_id=feedback_id)
