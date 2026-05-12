"""Template report generation helpers."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

from .confidence_calculator import ConfidenceResult
from .conflict_resolver import ResolvedResult
from .device_names import format_device_model
from .keyword_extractor import KeywordHit
from .log_parser import ParsedLog


@dataclass(frozen=True)
class DiagnosisReport:
    report_id: str
    template_type: str
    content: str
    variables: dict


def _select_template_type(
    resolved: ResolvedResult,
    confidence: ConfidenceResult,
    requested: str,
) -> str:
    if confidence.label == "低":
        return "low_confidence_v2"
    if resolved.secondary_rules or resolved.conflict_notes:
        return "conflict_v2"
    return requested


def _safe_join(values: list[str] | tuple[str, ...], fallback: str = "暂无数据") -> str:
    cleaned = [value for value in values if value]
    return ", ".join(cleaned) if cleaned else fallback


def _stringify_questionnaire_value(value) -> str:
    if isinstance(value, list):
        cleaned = [str(item).strip() for item in value if str(item).strip()]
        return ", ".join(cleaned)
    return str(value or "").strip()


def _format_reboot_pattern(value) -> str:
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


def _questionnaire_summary(questionnaire: dict | None) -> str:
    if not questionnaire:
        return "暂无数据"

    lines: list[str] = []
    device_model = _stringify_questionnaire_value(questionnaire.get("device_model"))
    ios_version = _stringify_questionnaire_value(questionnaire.get("ios_version"))
    reboot_pattern = _format_reboot_pattern(questionnaire.get("reboot_pattern"))
    backed_up = _stringify_questionnaire_value(questionnaire.get("backed_up"))
    multiple_panics = _stringify_questionnaire_value(questionnaire.get("multiple_panics"))
    repair_history = questionnaire.get("repair_history") or []

    if device_model:
        lines.append(f"机型补充：{device_model}")
    if ios_version:
        lines.append(f"系统补充：{ios_version}")
    if reboot_pattern:
        lines.append(f"重启模式：{reboot_pattern}")
    if backed_up:
        lines.append(f"是否已备份：{backed_up}")
    if multiple_panics:
        lines.append(f"是否多次 panic：{multiple_panics}")
    if isinstance(repair_history, list) and repair_history:
        lines.append(f"维修历史：{', '.join(str(item) for item in repair_history)}")

    for key, value in questionnaire.items():
        if key in {"device_model", "ios_version", "reboot_pattern", "backed_up", "multiple_panics", "repair_history"}:
            continue
        text = _stringify_questionnaire_value(value)
        if text:
            lines.append(f"{key}: {text}")

    return "\n".join(lines) if lines else "暂无数据"


def _questionnaire_self_check(questionnaire: dict | None) -> str:
    summary = _questionnaire_summary(questionnaire)
    if summary == "暂无数据":
        return summary
    return f"结合问诊补充先核对以下信息：\n{summary}"


def _build_variables(
    resolved: ResolvedResult,
    confidence: ConfidenceResult,
    parsed_log: ParsedLog,
    keyword_hits: list[KeywordHit],
    report_id: str,
    questionnaire: dict | None = None,
) -> dict:
    primary = resolved.primary_rule
    rule = primary.rule
    questionnaire = questionnaire or {}

    matched_keywords_str = ", ".join(kw.keyword for kw in keyword_hits) or "暂无数据"
    matched_keywords_detail = "\n".join(
        f"  - {kw.keyword}（{kw.category}，权重 {kw.weight}，强度 {kw.strength}）"
        for kw in keyword_hits
    ) or "暂无数据"

    next_questions = rule.get("auto_questions", [])
    next_questions_str = "\n".join(f"  - {q}" for q in next_questions) or "暂无"
    questionnaire_summary = _questionnaire_summary(questionnaire)
    user_self_check = _questionnaire_self_check(questionnaire)

    raw_device_model = parsed_log.device_model or str(questionnaire.get("device_model") or "").strip()
    device_model = format_device_model(raw_device_model, include_raw=True) or "暂无数据"
    ios_version = parsed_log.ios_version or str(questionnaire.get("ios_version") or "").strip() or "暂无数据"
    kernel_version = parsed_log.kernel_version or "暂无数据"
    panic_brief = parsed_log.panic_string[:200] if parsed_log.panic_string else "暂无数据"
    multiple_panics = str(questionnaire.get("multiple_panics") or "").strip().lower()

    return {
        "report_id": report_id,
        "created_at": _now_str(),
        "device_model": device_model,
        "product_type": device_model,
        "ios_version": ios_version,
        "kernel_version": kernel_version,
        "log_type": parsed_log.log_type,
        "log_count": "1",
        "panic_string_brief": panic_brief,
        "panic_string_full": parsed_log.panic_string or "暂无数据",
        "matched_rule_id": rule.get("rule_id", "暂无数据"),
        "rule_priority": rule.get("priority", "暂无数据"),
        "category": rule.get("category", "暂无数据"),
        "matched_keywords": matched_keywords_str,
        "matched_keywords_detail": matched_keywords_detail,
        "required_keywords_hit": _safe_join(list(primary.all_keywords_hit), "无"),
        "optional_keywords_hit": _safe_join(list(primary.any_keywords_hit), "无"),
        "helper_keywords_hit": _safe_join(list(primary.optional_keywords_hit), "无"),
        "exclude_keywords_hit": "无",
        "conflict_rules": "; ".join(resolved.conflict_notes) or "无冲突",
        "primary_suspect": rule.get("primary_suspect", "暂无数据"),
        "secondary_suspect": rule.get("secondary_suspect", "暂无数据"),
        "third_suspect": rule.get("third_suspect", "暂无数据"),
        "confidence_score": str(confidence.score),
        "confidence_label": confidence.label,
        "evidence_level": confidence.evidence_level,
        "symptoms": questionnaire_summary,
        "symptom_match_level": "已补充" if questionnaire else "暂无数据",
        "symptom_match_reason": questionnaire_summary,
        "backup_advice": rule.get("user_advice", "请先备份数据"),
        "flash_advice": "暂无数据",
        "flash_advice_technical": rule.get("technician_advice", "暂无数据"),
        "user_self_check": user_self_check,
        "repair_steps_user_friendly": rule.get("technician_advice", "暂无数据"),
        "repair_steps_technical": rule.get("technician_advice", "暂无数据"),
        "parts_to_test": "暂无数据",
        "avoid_actions": "暂无数据",
        "risk_notice": f"风险级别：{rule.get('risk_level', '未知')}",
        "next_questions": next_questions_str,
        "disclaimer": "本报告基于用户提供的日志和问诊信息进行初步分析，仅作为维修排查参考，不等同于 Apple 官方检测或最终维修结论。实际故障点需结合拆机检测、已知良品件测试和主板测量确认。",
        "verified_repair_result": "暂无数据",
        "recurrence_status": (
            "Yes"
            if multiple_panics in {"yes", "是", "true"}
            else "No" if multiple_panics else "暂无数据"
        ),
        "technician_notes": questionnaire_summary,
        "visible_keywords": matched_keywords_str,
        "low_confidence_reason": "日志信息不足，无法给出高置信度判断",
        "original_confidence": str(confidence.score),
        "adjusted_confidence": str(max(0, confidence.score - resolved.confidence_penalty)),
        "conflict_keywords": matched_keywords_str,
        "conflict_resolution_advice": "请上传多条原始 panic 日志",
        "valid_panic_count": "1",
        "dominant_category": rule.get("category", "暂无数据"),
        "consistency_level": "暂无数据",
        "top_keywords": matched_keywords_str,
        "top_rules": rule.get("rule_id", "暂无数据"),
        "outlier_logs": "无",
    }


def _fill_template(template: str, variables: dict) -> str:
    def replacer(match: re.Match) -> str:
        key = match.group(1)
        return str(variables.get(key, "暂无数据"))

    return re.sub(r"\{(\w+)\}", replacer, template)


def _normalize_report_content(content: str, template_type: str) -> str:
    text = (content or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return ""

    if template_type != "user_full_v2":
        return text

    lines = []
    for raw_line in text.split("\n"):
        line = raw_line.strip()
        if not line:
            lines.append("")
            continue

        bracket_heading = re.match(r"^[【\[]\s*([一二三四五六七八九十]+[、.．]\s*.+?)\s*[】\]]$", line)
        if bracket_heading:
            lines.append(f"## {bracket_heading.group(1).strip()}")
            continue

        normalized_title = (
            line.replace("【", "")
            .replace("】", "")
            .replace("[", "")
            .replace("]", "")
            .strip()
        )
        if normalized_title in {"iPhone Panic Log 完整诊断报告", "iPhone Panic Log 诊断报告", "完整诊断报告", "报告"}:
            continue

        lines.append(line)

    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _now_str() -> str:
    from datetime import datetime

    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def generate_report(
    template_type: str,
    resolved: ResolvedResult,
    confidence: ConfidenceResult,
    parsed_log: ParsedLog,
    keyword_hits: list[KeywordHit],
    templates: dict,
    questionnaire: dict | None = None,
) -> DiagnosisReport:
    report_id = str(uuid.uuid4())
    actual_type = _select_template_type(resolved, confidence, template_type)

    template_str = templates.get("templates", {}).get(actual_type, "")
    if not template_str:
        template_str = "诊断报告生成失败：未找到模板 {template_type}"

    variables = _build_variables(
        resolved,
        confidence,
        parsed_log,
        keyword_hits,
        report_id,
        questionnaire,
    )
    content = _normalize_report_content(_fill_template(template_str, variables), actual_type)

    return DiagnosisReport(
        report_id=report_id,
        template_type=actual_type,
        content=content,
        variables=variables,
    )
