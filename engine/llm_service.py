"""LLM service for AI-assisted diagnosis fallback and report generation."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any

import httpx

from .device_names import format_device_model

logger = logging.getLogger(__name__)

PROVIDER_BASE_URLS = {
    "deepseek": "https://api.deepseek.com/v1",
    "openai": "https://api.openai.com/v1",
    "qwen": "https://dashscope.aliyuncs.com/compatible-mode/v1",
}

DEFAULT_TIMEOUT_SECONDS = 90.0
SUPPORTED_PROVIDERS = frozenset((*PROVIDER_BASE_URLS.keys(), "custom"))

FALLBACK_SYSTEM_PROMPT = """你是一位资深的 iPhone 硬件维修工程师，精通 iOS panic 日志分析。
用户提供了一段 iPhone panic 日志，规则引擎无法给出高置信度判断。请你结合日志、已知规则摘要和关键词，输出严格 JSON：

{
  "category": "故障分类，例如：传感器/热管理、显示、触控、存储/NAND、基带、无线、供电、软件/系统重启等",
  "primary_suspect": "一线最可疑的硬件或系统模块",
  "secondary_suspect": "次级怀疑对象",
  "reasoning": "简洁推理，控制在 100 字内",
  "risk_level": "高 / 中 / 低",
  "confidence_note": "对这个判断把握程度的简短说明"
}

参考规则摘要：
{rules_summary}

要求：
- 只输出 JSON，不要输出解释文字，不要使用 Markdown 代码块。
- 如果日志信息不足，也要基于现有线索给出最合理的推断，不要直接写“无法判断”。
- 优先考虑硬件故障，但也要识别系统重启、watchdog、JetsamEvent 等软件/系统路径。
- 注意 sensor 值、关键进程名、panic 类型之间的关系。"""

REPORT_SYSTEM_PROMPT = """你是 Apple Genius Bar 的高级技术顾问。请根据下面的诊断数据生成最终报告。

风格要求：
- 语气专业、简洁、可信，像苹果官方服务报告。
- 使用清晰的标题层级与分段。
- 中文撰写，保留必要的英文技术术语。
- 不要虚构未出现的硬件型号或检测结果。

报告类型要求：
{report_type_instruction}

输出要求：
- 只输出最终报告正文，不要输出分析过程。
- 保持结构清晰，优先使用短段落和项目列表。
- 如果是免费版，避免展开详细维修步骤；如果是完整版，给出具体建议；如果是维修师傅版，使用更专业的术语和检查点。

诊断数据：
{diagnosis_json}

可参考的模板报告：
{template_report}"""

REPORT_TYPE_INSTRUCTIONS = {
    "free_triage_v2": (
        "这是免费初筛报告，只给出摘要、大方向判断和下一步建议，"
        "不要展开详细维修步骤，也不要写成完整工单。"
    ),
    "user_full_v2": (
        "这是完整报告，需要给出明确的分析、具体的处理建议和可执行的验证步骤。"
    ),
    "technician_v2": (
        "这是维修师傅版报告，使用更专业的术语，包含检查点、测量点、排查顺序和必要的技术提示。"
    ),
}

DEFAULT_FALLBACK_DIAGNOSIS = {
    "category": "无法判断",
    "primary_suspect": "需要更多日志",
    "secondary_suspect": "请补充 panicString 和完整日志",
    "reasoning": "LLM 调用失败或返回无效数据",
    "risk_level": "未知",
    "confidence_note": "当前信息不足，无法给出可靠判断",
}

_REBOOT_FALLBACK = {
    "category": "系统重启/不稳定",
    "primary_suspect": "系统服务或供电链路",
    "secondary_suspect": "异常进程、内核 watchdog 或电源管理",
    "reasoning": "日志中存在重启、不稳定或 watchdog 相关线索，优先按系统重启路径排查。",
    "risk_level": "中",
    "confidence_note": "基于重启相关关键词做出的保守推断",
}

_THERMAL_FALLBACK = {
    "category": "传感器/热管理",
    "primary_suspect": "传感器排线或尾插总成",
    "secondary_suspect": "电池、供电或主板传感器链路",
    "reasoning": "日志中出现 thermalmonitord、Missing sensor 或 PRS0 等典型线索，优先按传感器链路排查。",
    "risk_level": "高",
    "confidence_note": "传感器链路线索明显",
}

_DISPLAY_FALLBACK = {
    "category": "显示",
    "primary_suspect": "屏幕总成或显示排线",
    "secondary_suspect": "主板显示供电或 MIPI DSI 链路",
    "reasoning": "日志中出现 DCP PANIC、MIPIDSI 或显示相关关键字。",
    "risk_level": "高",
    "confidence_note": "显示链路线索明显",
}

_STORAGE_FALLBACK = {
    "category": "存储/NAND",
    "primary_suspect": "NAND 存储芯片",
    "secondary_suspect": "硬盘供电、主板焊点或存储链路",
    "reasoning": "日志中出现 ANS2、NAND、Unexpected link down 等存储链路线索。",
    "risk_level": "高",
    "confidence_note": "存储故障线索明显",
}

_BASEBAND_FALLBACK = {
    "category": "基带",
    "primary_suspect": "基带或射频链路",
    "secondary_suspect": "天线、基带供电或相关板层",
    "reasoning": "日志中出现 baseband、CommCenter 或无服务相关线索。",
    "risk_level": "高",
    "confidence_note": "基带链路线索明显",
}


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    api_key: str
    model: str
    base_url: str
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    enabled: bool = True


class LLMService:
    """Multi-provider LLM client for diagnosis fallback and report generation."""

    def __init__(
        self,
        provider: str,
        api_key: str,
        model: str,
        base_url: str = "",
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        enabled: bool = True,
    ) -> None:
        provider_normalized = provider.strip().lower()
        resolved_base_url = base_url.strip()
        if provider_normalized in PROVIDER_BASE_URLS and not resolved_base_url:
            resolved_base_url = PROVIDER_BASE_URLS[provider_normalized]

        self._config = LLMConfig(
            provider=provider_normalized,
            api_key=api_key.strip(),
            model=model.strip(),
            base_url=resolved_base_url.rstrip("/"),
            timeout_seconds=timeout_seconds,
            enabled=enabled,
        )

    @property
    def config(self) -> LLMConfig:
        return self._config

    @property
    def enabled(self) -> bool:
        return self._config.enabled

    async def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.3) -> str:
        """Call the configured LLM and return plain text content."""
        if not self._config.enabled:
            raise RuntimeError("LLM service is disabled")
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        return await self._call_api(messages, temperature)

    async def diagnose_fallback(
        self,
        raw_text: str,
        parsed_log: object,
        keyword_hits: list,
        rules_summary: str = "",
        search_context: str = "",
    ) -> dict:
        """Use AI to infer a fallback diagnosis when the rule engine is uncertain."""
        system_prompt = FALLBACK_SYSTEM_PROMPT.replace(
            "{rules_summary}",
            rules_summary.strip() or "暂无规则摘要",
        )

        raw_device_model = getattr(parsed_log, "device_model", "")
        device_model = format_device_model(raw_device_model, include_raw=True) or "未知"
        ios_version = getattr(parsed_log, "ios_version", "") or "未知"
        keyword_list = [self._keyword_text(kw) for kw in keyword_hits]
        keywords_str = ", ".join([kw for kw in keyword_list if kw]) or "无"

        user_prompt = (
            f"设备型号：{device_model}\n"
            f"系统版本：iOS {ios_version}\n"
            f"关键词命中：{keywords_str}\n\n"
        )
        
        if search_context:
            user_prompt += f"参考搜索结果：\n{search_context}\n\n"
            
        user_prompt += f"日志原文节选：\n{raw_text[:3500]}"

        try:
            response = await self.chat(system_prompt, user_prompt, temperature=0.2)
            payload = self._parse_json_response(response)
            return self._normalize_diagnosis_payload(payload, raw_text)
        except Exception:
            logger.exception("LLM fallback diagnosis failed")
            return self._heuristic_fallback(raw_text)

    async def generate_report(
        self,
        diagnosis_data: dict,
        report_type: str,
        template_report: str = "",
    ) -> str:
        """Generate an Apple-style report from the rule-based diagnosis data."""
        instruction = REPORT_TYPE_INSTRUCTIONS.get(
            report_type,
            REPORT_TYPE_INSTRUCTIONS["user_full_v2"],
        )
        system_prompt = REPORT_SYSTEM_PROMPT.format(
            report_type_instruction=instruction,
            diagnosis_json=json.dumps(diagnosis_data, ensure_ascii=False, indent=2),
            template_report=template_report.strip() or "无",
        )
        user_prompt = (
            "请把上面的诊断数据整理成最终报告。"
            "报告要自然成文，不要照抄 JSON。"
        )

        try:
            response = await self.chat(system_prompt, user_prompt, temperature=0.35)
            return self._finalize_report(report_type, response, diagnosis_data, template_report)
        except Exception:
            logger.exception("LLM report generation failed")
            fallback = template_report or _build_minimal_report(diagnosis_data, report_type)
            return self._finalize_report(report_type, fallback, diagnosis_data, template_report)

    async def _call_api(self, messages: list[dict[str, str]], temperature: float = 0.3) -> str:
        if not self._config.base_url:
            raise ValueError("LLM base_url is empty")
        if not self._config.api_key:
            raise ValueError("LLM api_key is empty")

        url = f"{self._config.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._config.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        body = {
            "model": self._config.model,
            "messages": messages,
            "temperature": temperature,
        }

        async with httpx.AsyncClient(timeout=self._config.timeout_seconds) as client:
            resp = await client.post(url, json=body, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    @staticmethod
    def _parse_json_response(text: str) -> dict[str, Any]:
        cleaned = LLMService._sanitize_llm_output(text)
        if cleaned.startswith("```"):
            lines = [line for line in cleaned.splitlines() if not line.strip().startswith("```")]
            cleaned = "\n".join(lines).strip()

        try:
            payload = json.loads(cleaned)
        except json.JSONDecodeError:
            start = cleaned.find("{")
            end = cleaned.rfind("}") + 1
            if start >= 0 and end > start:
                payload = json.loads(cleaned[start:end])
            else:
                raise

        if not isinstance(payload, dict):
            raise ValueError("LLM fallback response must be a JSON object")
        return payload

    @staticmethod
    def _keyword_text(keyword: object) -> str:
        if hasattr(keyword, "keyword"):
            return str(getattr(keyword, "keyword"))
        return str(keyword)

    def _normalize_diagnosis_payload(self, payload: dict[str, Any], raw_text: str) -> dict[str, str]:
        normalized = dict(DEFAULT_FALLBACK_DIAGNOSIS)
        normalized.update(
            {
                "category": self._clean_text(payload.get("category")) or normalized["category"],
                "primary_suspect": self._clean_text(payload.get("primary_suspect"))
                or normalized["primary_suspect"],
                "secondary_suspect": self._clean_text(payload.get("secondary_suspect"))
                or normalized["secondary_suspect"],
                "reasoning": self._clean_text(payload.get("reasoning"))
                or self._clean_text(payload.get("analysis"))
                or self._heuristic_reasoning(raw_text),
                "risk_level": self._clean_text(payload.get("risk_level")) or normalized["risk_level"],
                "confidence_note": self._clean_text(payload.get("confidence_note"))
                or normalized["confidence_note"],
            }
        )
        return normalized

    def _heuristic_fallback(self, raw_text: str) -> dict[str, str]:
        lowered = raw_text.lower()
        if any(token in lowered for token in ("thermalmonitord", "missing sensor", "prs0", "mic1")):
            return dict(_THERMAL_FALLBACK)
        if any(token in lowered for token in ("dcp panic", "mipidsi", "iomfb", "display")):
            return dict(_DISPLAY_FALLBACK)
        if any(token in lowered for token in ("ans2", "nand", "unexpected link down", "nvme")):
            return dict(_STORAGE_FALLBACK)
        if any(token in lowered for token in ("baseband", "commcenter", "no service", "无服务")):
            return dict(_BASEBAND_FALLBACK)
        if any(token in lowered for token in ("watchdog", "reboot", "restart", "重启", "panic")):
            return dict(_REBOOT_FALLBACK)
        return dict(DEFAULT_FALLBACK_DIAGNOSIS)

    @staticmethod
    def _clean_text(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, str):
            return LLMService._sanitize_llm_output(value)
        return LLMService._sanitize_llm_output(str(value))

    @staticmethod
    def _sanitize_llm_output(text: str) -> str:
        if not text:
            return ""

        cleaned = re.sub(r"<think\b[^>]*>.*?</think>", "", text, flags=re.IGNORECASE | re.DOTALL)
        cleaned = re.sub(r"<analysis\b[^>]*>.*?</analysis>", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
        cleaned = cleaned.strip()

        if cleaned.startswith("```"):
            lines = [line for line in cleaned.splitlines() if not line.strip().startswith("```")]
            cleaned = "\n".join(lines).strip()

        return cleaned

    @staticmethod
    def _finalize_report(
        report_type: str,
        text: str,
        diagnosis_data: dict[str, Any],
        template_report: str = "",
    ) -> str:
        cleaned = LLMService._sanitize_llm_output(text)
        if report_type == "free_triage_v2":
            return _format_free_triage_report(cleaned or template_report, diagnosis_data)
        if report_type == "user_full_v2":
            return _format_full_report(cleaned or template_report, diagnosis_data)
        return cleaned

    @staticmethod
    def _heuristic_reasoning(raw_text: str) -> str:
        lowered = raw_text.lower()
        if "watchdog" in lowered:
            return "日志中出现 watchdog 相关线索，优先按进程卡死或系统不稳定路径排查。"
        if any(token in lowered for token in ("thermalmonitord", "missing sensor", "prs0")):
            return "日志中出现传感器/热管理相关线索，优先按传感器链路排查。"
        if any(token in lowered for token in ("ans2", "nand", "nvme")):
            return "日志中出现存储链路相关线索，优先按 NAND 或存储供电方向排查。"
        if any(token in lowered for token in ("dcp panic", "mipidsi")):
            return "日志中出现显示链路相关线索，优先按屏幕总成或显示供电方向排查。"
        return "当前日志信息不足，建议结合完整 panic 日志和近邻故障现象继续判断。"


def _build_minimal_report(diagnosis_data: dict, report_type: str) -> str:
    category = diagnosis_data.get("category", "无法判断")
    primary = diagnosis_data.get("primary_suspect", "需要更多日志")
    secondary = diagnosis_data.get("secondary_suspect", "请补充更多诊断信息")
    confidence = diagnosis_data.get("confidence_label", "未知")
    evidence = diagnosis_data.get("evidence_level", "D")

    if report_type == "free_triage_v2":
        return (
            "设备诊断摘要\n"
            f"故障方向：{category}\n"
            f"一线怀疑：{primary}\n"
            f"参考建议：{secondary}\n"
            f"置信度：{confidence} / 证据等级：{evidence}"
        )

    if report_type == "technician_v2":
        return (
            "技术诊断报告\n"
            f"Category: {category}\n"
            f"Primary suspect: {primary}\n"
            f"Secondary suspect: {secondary}\n"
            f"Confidence: {confidence} / Evidence: {evidence}"
        )

    return (
        "完整诊断报告\n"
        f"故障方向：{category}\n"
        f"一线怀疑：{primary}\n"
        f"备选方向：{secondary}\n"
        f"置信度：{confidence} / 证据等级：{evidence}"
    )


def _format_free_triage_report(text: str, diagnosis_data: dict[str, Any]) -> str:
    normalized = _normalize_markdown_layout(text)

    summary = (
        _extract_markdown_section(normalized, ("初步结论", "诊断结论", "结论"))
        or _extract_first_content_paragraph(normalized)
        or _build_free_summary(diagnosis_data)
    )
    next_steps = _extract_list_items_from_section(
        normalized,
        ("下一步建议", "建议", "建议方向", "后续建议"),
    )
    if not next_steps:
        next_steps = _build_free_next_steps(diagnosis_data)

    device_model = format_device_model(_safe_value(diagnosis_data.get("device_model"), "暂无数据"), include_raw=True) or "暂无数据"
    ios_version = _safe_value(diagnosis_data.get("ios_version"), "暂无数据")
    log_type = _safe_value(diagnosis_data.get("log_type"), "未知")

    if ios_version != "暂无数据" and not ios_version.startswith("iOS "):
        ios_version = f"iOS {ios_version}"

    lines = [
        "# iPhone 重启日志初步分析报告",
        "",
        f"**机型：** {device_model}",
        f"**系统：** {ios_version}",
        f"**日志类型：** {log_type}",
        "",
        "## 初步结论",
        summary.strip(),
        "",
        "## 下一步建议",
    ]
    lines.extend(f"{index}. {item}" for index, item in enumerate(next_steps, start=1))
    lines.extend(
        [
            "",
            "> **提示：** 本报告基于 panic log 的初步筛查结果，不等同于最终维修结论。最终定位仍需结合复现现象、已知良品件交叉测试及必要的硬件检测综合确认。",
        ]
    )
    return "\n".join(lines).strip()


def _format_full_report(text: str, diagnosis_data: dict[str, Any]) -> str:
    normalized = _normalize_full_report_markdown(text)
    if not normalized:
        return _build_full_report_fallback(diagnosis_data)
    return normalized


def _normalize_full_report_markdown(text: str) -> str:
    cleaned = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not cleaned:
        return ""

    lines = cleaned.split("\n")
    normalized_lines: list[str] = []

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            normalized_lines.append("")
            continue

        bracket_heading = re.match(r"^[【\[]\s*([一二三四五六七八九十]+[、.．]\s*.+?)\s*[】\]]$", line)
        if bracket_heading:
            normalized_lines.append(f"## {bracket_heading.group(1).strip()}")
            continue

        bold_heading = re.match(r"^\*\*\s*([一二三四五六七八九十]+[、.．]\s*.+?)\s*\*\*$", line)
        if bold_heading:
            normalized_lines.append(f"## {bold_heading.group(1).strip()}")
            continue

        bold_field = re.match(r"^\*\*\s*([^*：:]{1,24})\s*[：:]\s*\*\*\s*(.+)$", line)
        if bold_field:
            normalized_lines.append(f"- {bold_field.group(1).strip()}：{bold_field.group(2).strip()}")
            continue

        normalized_title = (
            line.replace("**", "")
            .replace("【", "")
            .replace("】", "")
            .replace("[", "")
            .replace("]", "")
            .strip()
        )
        if normalized_title in {"报告", "完整诊断报告", "iPhone Panic Log 诊断报告", "iPhone Panic Log 完整诊断报告"}:
            continue

        normalized_lines.append(line)

    compact = "\n".join(normalized_lines)
    compact = re.sub(r"\n{3,}", "\n\n", compact).strip()
    if not compact:
        return ""

    blocks = [block.strip() for block in re.split(r"\n{2,}", compact) if block.strip()]
    filtered_blocks: list[str] = []
    first_heading_seen = False

    for block in blocks:
        if block.startswith("## "):
            first_heading_seen = True
            filtered_blocks.append(block)
            continue

        if not first_heading_seen:
            metadata_only = all(
                re.match(r"^(?:- )?(报告编号|生成时间|设备型号|设备信息|设备|系统版本|系统|日志类型|样本数量)\s*[：:]", line.strip())
                for line in block.splitlines()
                if line.strip()
            )
            if metadata_only:
                continue

        filtered_blocks.append(block)

    normalized = "\n\n".join(filtered_blocks).strip()
    if "## " not in normalized:
        return _build_full_report_fallback(diagnosis_data, normalized)
    return normalized


def _build_full_report_fallback(diagnosis_data: dict[str, Any], extra_text: str = "") -> str:
    category = _safe_value(diagnosis_data.get("category"), "待进一步判断")
    primary = _safe_value(diagnosis_data.get("primary_suspect"), "待进一步确认")
    secondary = _safe_value(diagnosis_data.get("secondary_suspect"), "暂无")
    confidence = _safe_value(diagnosis_data.get("confidence_label"), "未知")
    evidence = _safe_value(diagnosis_data.get("evidence_level"), "待确认")
    symptoms = _safe_value(diagnosis_data.get("symptoms"), "暂无补充信息")
    risk_notice = _safe_value(diagnosis_data.get("risk_notice"), "请结合实机检测确认。")
    next_questions = _safe_value(diagnosis_data.get("next_questions"), "暂无")

    parts = [
        "## 一、初步结论",
        f"本次日志当前优先指向“{category}”方向，核心怀疑对象为“{primary}”，次级怀疑方向为“{secondary}”。当前置信度为“{confidence}”，证据等级为“{evidence}”。",
        "",
        "## 二、诊断依据",
        extra_text.strip() or "本报告已结合 panic 日志特征、命中关键词与规则结果进行归纳，建议重点关注与结论直接相关的异常片段。",
        "",
        "## 三、现象与补充信息",
        symptoms,
        "",
        "## 四、维修建议",
        risk_notice,
        "",
        "## 五、建议继续补充的信息",
        next_questions,
    ]
    return "\n".join(parts).strip()


def _normalize_markdown_layout(text: str) -> str:
    cleaned = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not cleaned:
        return ""

    cleaned = re.sub(r"\s*---\s*", "\n\n---\n\n", cleaned)
    cleaned = re.sub(r"\s+(?=##?\s)", "\n\n", cleaned)
    cleaned = re.sub(r"\s+(?=>\s)", "\n\n", cleaned)
    cleaned = re.sub(r"\s+(?=-\s)", "\n", cleaned)
    cleaned = re.sub(r"\s+(?=\d+\.\s)", "\n", cleaned)
    cleaned = re.sub(r"(?<!\n)(\*\*[^*\n]{1,32}：\*\*)", r"\n\1", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _extract_markdown_section(text: str, headings: tuple[str, ...]) -> str:
    for heading in headings:
        pattern = rf"^##\s*{re.escape(heading)}\s*$([\s\S]*?)(?=^##\s+|\Z)"
        match = re.search(pattern, text, flags=re.MULTILINE)
        if match:
            section = match.group(1).strip()
            if section:
                return section
    return ""


def _extract_first_content_paragraph(text: str) -> str:
    blocks = [block.strip() for block in re.split(r"\n{2,}", text) if block.strip()]
    for block in blocks:
        if block.startswith("#") or block == "---":
            continue
        if block.startswith("**机型：**") or block.startswith("**系统：**") or block.startswith("**日志类型：**"):
            continue
        if block.startswith(">"):
            continue
        return _strip_markdown(block)
    return ""


def _extract_list_items_from_section(text: str, headings: tuple[str, ...]) -> list[str]:
    section = _extract_markdown_section(text, headings)
    if not section:
        return []
    items: list[str] = []
    for line in section.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if re.match(r"^[-*]\s+", stripped):
            items.append(_strip_markdown(re.sub(r"^[-*]\s+", "", stripped)))
        elif re.match(r"^\d+\.\s+", stripped):
            items.append(_strip_markdown(re.sub(r"^\d+\.\s+", "", stripped)))
    return [item for item in items if item]


def _strip_markdown(text: str) -> str:
    stripped = text.strip()
    stripped = re.sub(r"^#{1,6}\s*", "", stripped)
    stripped = stripped.replace("**", "").replace("__", "").replace("`", "")
    stripped = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", stripped)
    return re.sub(r"\s{2,}", " ", stripped).strip()


def _safe_value(value: Any, fallback: str) -> str:
    text = str(value or "").strip()
    if not text or text in {"未知", "unknown", "Unknown"}:
        return fallback
    return text


def _build_free_summary(diagnosis_data: dict[str, Any]) -> str:
    category = _safe_value(diagnosis_data.get("category"), "待进一步判断")
    primary = _safe_value(diagnosis_data.get("primary_suspect"), "待进一步检测")
    secondary = _safe_value(diagnosis_data.get("secondary_suspect"), "可作为次级排查方向")
    keywords = _safe_value(diagnosis_data.get("keywords"), "暂无明显关键词")
    confidence_label = _safe_value(diagnosis_data.get("confidence_label"), "未知")
    confidence_score = diagnosis_data.get("confidence_score", "未知")
    evidence_level = _safe_value(diagnosis_data.get("evidence_level"), "未知")
    return (
        f"本次 panic 日志初步指向 **{category}** 方向，优先怀疑 **{primary}**，"
        f"其次建议关注 **{secondary}**。当前命中的关键信号包括 **{keywords}**，"
        f"整体判断置信度为 **{confidence_label}**（内部评分 {confidence_score} / 证据等级 {evidence_level}）。"
    )


def _build_free_next_steps(diagnosis_data: dict[str, Any]) -> list[str]:
    primary = _safe_value(diagnosis_data.get("primary_suspect"), "当前最高优先级方向")
    secondary = _safe_value(diagnosis_data.get("secondary_suspect"), "相关连接链路")
    return [
        f"优先围绕 {primary} 做进一步确认，先排查最可能的硬件方向。",
        f"如首要方向未发现异常，再继续检查 {secondary} 及其连接状态。",
        "结合近期是否摔碰、进液、维修或更换过配件的信息，再决定下一步拆机或送修方案。",
    ]


def build_rules_summary(rules: list[dict]) -> str:
    """Build a compact summary of active rules for the LLM prompt."""
    categories: dict[str, list[str]] = {}
    for rule in rules:
        category = rule.get("category") or "未分类"
        name = rule.get("rule_name") or rule.get("rule_id") or ""
        categories.setdefault(category, [])
        if name and name not in categories[category]:
            categories[category].append(name)

    lines: list[str] = []
    for category in sorted(categories):
        names = categories[category][:5]
        lines.append(f"- {category}: {', '.join(names)}")
    return "\n".join(lines)
