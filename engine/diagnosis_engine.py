"""Diagnosis engine entry point that chains parsing, rules, confidence, and AI."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace

from .confidence_calculator import ConfidenceResult, calculate_confidence
from .conflict_resolver import ResolvedResult, resolve_conflicts
from .data_loader import DataLoader
from .device_names import format_device_model
from .keyword_extractor import KeywordHit, extract_keywords
from .llm_service import LLMService, build_rules_summary
from .log_parser import ParsedLog, parse_log
from .report_generator import DiagnosisReport, generate_report
from .rule_matcher import RuleMatch, match_rules

# Avoid circular import by importing SearchService only for type hinting
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from server.services.search_service import SearchService

logger = logging.getLogger(__name__)

AI_FALLBACK_THRESHOLD = 70
ProgressCallback = Callable[[str, int, str], Awaitable[None] | None]


@dataclass(frozen=True)
class DiagnosisResult:
    parsed_log: ParsedLog
    keyword_hits: tuple[KeywordHit, ...]
    matched_rules: tuple[RuleMatch, ...]
    resolved: ResolvedResult
    confidence: ConfidenceResult
    report: DiagnosisReport
    ai_fallback_used: bool = False
    ai_report_used: bool = False


class DiagnosisEngine:
    def __init__(
        self,
        data_dir: str = "data/",
        llm_service: LLMService | None = None,
        search_service: SearchService | None = None,
    ):
        self._loader = DataLoader(data_dir)
        self._llm = llm_service if llm_service and llm_service.enabled else None
        self._search = search_service if search_service and search_service.enabled else None

    async def diagnose(
        self,
        raw_text: str,
        template_type: str = "free_triage_v2",
        questionnaire: dict | None = None,
        use_ai: bool = True,
        use_search: bool = True,
        progress_callback: ProgressCallback | None = None,
    ) -> DiagnosisResult:
        await self._emit_progress(progress_callback, "parsing_log", 72, "Parsing panic log")
        parsed = parse_log(raw_text)

        await self._emit_progress(progress_callback, "matching_rules", 78, "Matching diagnosis rules")
        keyword_table = self._loader.get_keywords()
        keyword_hits = extract_keywords(parsed.raw_text, keyword_table)

        rules = self._loader.get_rules()
        matched = match_rules(keyword_hits, parsed, rules)

        await self._emit_progress(progress_callback, "confidence_calc", 84, "Calculating confidence score")
        conflicts = self._loader.get_conflicts()
        resolved = self._resolve_rules(matched, conflicts)

        confidence_model = self._loader.get_confidence_model()
        confidence = calculate_confidence(
            resolved,
            list(keyword_hits),
            parsed,
            questionnaire,
            confidence_model,
        )

        ai_fallback_used = False
        if use_ai and self._should_use_ai_fallback(matched, confidence):
            search_context = ""
            if use_search and self._search:
                await self._emit_progress(progress_callback, "web_search", 86, "Searching web for similar cases")
                query = self._build_search_query(parsed, keyword_hits)
                search_context = await self._search.get_search_context(query)

            await self._emit_progress(progress_callback, "ai_fallback", 88, "Running AI fallback diagnosis")
            ai_result = await self._run_ai_fallback(raw_text, parsed, keyword_hits, rules, search_context)
            if self._looks_like_ai_diagnosis(ai_result):
                resolved = self._merge_ai_result(resolved, ai_result)
                ai_fallback_used = True

        await self._emit_progress(progress_callback, "report_generating", 94, "Generating diagnosis report")
        templates = self._loader.get_templates()
        template_report = generate_report(
            template_type,
            resolved,
            confidence,
            parsed,
            list(keyword_hits),
            templates,
            questionnaire=questionnaire,
        )

        ai_report_used = False
        final_report = template_report
        if use_ai and self._llm is not None:
            await self._emit_progress(progress_callback, "ai_report", 97, "Generating AI-assisted report")
            diagnosis_data = self._build_diagnosis_data(
                parsed,
                keyword_hits,
                resolved,
                confidence,
                questionnaire,
            )
            ai_content = await self._run_ai_report(diagnosis_data, template_type, template_report.content)
            if ai_content and ai_content.strip() and ai_content.strip() != template_report.content.strip():
                final_report = replace(template_report, content=ai_content)
                ai_report_used = True

        return DiagnosisResult(
            parsed_log=parsed,
            keyword_hits=tuple(keyword_hits),
            matched_rules=tuple(matched),
            resolved=resolved,
            confidence=confidence,
            report=final_report,
            ai_fallback_used=ai_fallback_used,
            ai_report_used=ai_report_used,
        )

    @staticmethod
    async def _emit_progress(progress_callback: ProgressCallback | None, stage: str, progress: int, message: str) -> None:
        if progress_callback is None:
            return
        result = progress_callback(stage, progress, message)
        if hasattr(result, "__await__"):
            await result  # type: ignore[func-returns-value]

    def _resolve_rules(self, matched: list[RuleMatch], conflicts: list[dict]) -> ResolvedResult:
        if matched:
            return resolve_conflicts(matched, conflicts)

        default_rule = {
            "rule_id": "NO-MATCH",
            "status": "Active",
            "priority": "P3",
            "category": "未匹配",
            "rule_name": "无匹配规则",
            "keywords_all": [],
            "keywords_any": [],
            "keywords_optional": [],
            "keywords_exclude": [],
            "primary_suspect": "需要更多日志",
            "secondary_suspect": "请补充 panicString / 完整 panic 日志",
            "third_suspect": "",
            "user_advice": "请上传完整的 panic-full 日志和最近一次重启前后的信息",
            "technician_advice": "要求用户提供原始 .ips 文件与连续的故障日志",
            "auto_questions": [
                "请上传包含 panicString 的完整日志",
                "近期是否更换过屏幕、电池或尾插？",
            ],
            "risk_level": "未知",
        }
        default_match = RuleMatch(
            rule=default_rule,
            all_keywords_hit=[],
            any_keywords_hit=[],
            optional_keywords_hit=[],
            exclude_keywords_hit=[],
        )
        return ResolvedResult(
            primary_rule=default_match,
            secondary_rules=(),
            dropped_rules=(),
            conflict_notes=("无匹配规则",),
            confidence_penalty=0,
        )

    def _should_use_ai_fallback(self, matched: list[RuleMatch], confidence: ConfidenceResult) -> bool:
        if self._llm is None:
            return False
        return (not matched) or confidence.score < AI_FALLBACK_THRESHOLD

    async def _run_ai_fallback(
        self,
        raw_text: str,
        parsed: ParsedLog,
        keyword_hits: list[KeywordHit],
        rules: list[dict],
        search_context: str = "",
    ) -> dict:
        rules_summary = build_rules_summary(rules)
        try:
            return await self._llm.diagnose_fallback(
                raw_text, parsed, keyword_hits, rules_summary, search_context=search_context
            )
        except Exception:
            logger.exception("AI fallback diagnosis failed in diagnosis engine")
            return {}

    def _build_search_query(self, parsed: ParsedLog, keyword_hits: list[KeywordHit]) -> str:
        device = format_device_model(parsed.device_model) or "iPhone"
        panic_string = parsed.panic_string or ""
        keywords = [kw.keyword for kw in keyword_hits if len(kw.keyword) > 3][:3]
        
        query_parts = [device, "panic log"]
        if panic_string:
            # Clean up panic string to keep key tokens
            clean_panic = re.sub(r"0x[0-9a-fA-F]+", "", panic_string)
            clean_panic = " ".join(clean_panic.split()[:5])
            query_parts.append(clean_panic)
        
        if keywords:
            query_parts.extend(keywords)
            
        return " ".join(query_parts)

    async def _run_ai_report(
        self,
        diagnosis_data: dict,
        template_type: str,
        template_report: str,
    ) -> str:
        try:
            return await self._llm.generate_report(diagnosis_data, template_type, template_report)
        except Exception:
            logger.exception("AI report generation failed in diagnosis engine")
            return template_report

    @staticmethod
    def _looks_like_ai_diagnosis(ai_result: dict) -> bool:
        if not ai_result:
            return False
        category = str(ai_result.get("category", "")).strip()
        primary = str(ai_result.get("primary_suspect", "")).strip()
        if not category or category == "无法判断":
            return False
        if not primary:
            return False
        return True

    @staticmethod
    def _merge_ai_result(resolved: ResolvedResult, ai_result: dict) -> ResolvedResult:
        primary_rule = resolved.primary_rule
        merged_rule = dict(primary_rule.rule)
        for field in ("category", "primary_suspect", "secondary_suspect", "risk_level"):
            value = ai_result.get(field)
            if value:
                merged_rule[field] = value

        merged_match = RuleMatch(
            rule=merged_rule,
            all_keywords_hit=primary_rule.all_keywords_hit,
            any_keywords_hit=primary_rule.any_keywords_hit,
            optional_keywords_hit=primary_rule.optional_keywords_hit,
            exclude_keywords_hit=primary_rule.exclude_keywords_hit,
        )
        notes = resolved.conflict_notes
        if "AI 兜底诊断" not in notes:
            notes = notes + ("AI 兜底诊断",)
        return ResolvedResult(
            primary_rule=merged_match,
            secondary_rules=resolved.secondary_rules,
            dropped_rules=resolved.dropped_rules,
            conflict_notes=notes,
            confidence_penalty=resolved.confidence_penalty,
        )

    @staticmethod
    def _build_diagnosis_data(
        parsed: ParsedLog,
        keyword_hits: list[KeywordHit],
        resolved: ResolvedResult,
        confidence: ConfidenceResult,
        questionnaire: dict | None = None,
    ) -> dict:
        primary_rule = resolved.primary_rule.rule
        questionnaire = questionnaire or {}
        raw_device_model = parsed.device_model or str(questionnaire.get("device_model") or "").strip()
        device_model = format_device_model(raw_device_model, include_raw=True) or "未知"
        ios_version = parsed.ios_version or str(questionnaire.get("ios_version") or "").strip() or "未知"
        questionnaire_summary: list[str] = []

        def stringify(value, key: str = "") -> str:
            if key == "reboot_pattern":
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
            if isinstance(value, list):
                return ", ".join(str(item) for item in value if item)
            return str(value or "").strip()

        for key, value in questionnaire.items():
            rendered = stringify(value, key)
            if rendered:
                questionnaire_summary.append(f"{key}: {rendered}")

        return {
            "device_model": device_model,
            "ios_version": ios_version,
            "kernel_version": parsed.kernel_version or "未知",
            "log_type": parsed.log_type,
            "category": primary_rule.get("category", "未知"),
            "primary_suspect": primary_rule.get("primary_suspect", "未知"),
            "secondary_suspect": primary_rule.get("secondary_suspect", "未知"),
            "third_suspect": primary_rule.get("third_suspect", "未知"),
            "keywords": ", ".join(kw.keyword for kw in keyword_hits) or "无",
            "confidence_score": confidence.score,
            "confidence_label": confidence.label,
            "evidence_level": confidence.evidence_level,
            "conflict_notes": list(resolved.conflict_notes),
            "questionnaire_answers": questionnaire,
            "questionnaire_summary": "\n".join(questionnaire_summary) if questionnaire_summary else "暂无补充信息",
        }
