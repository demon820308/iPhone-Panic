"""识别日志类型，提取结构化字段。"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ParsedLog:
    log_type: str  # "panic-full" | "panic-base" | "JetsamEvent" | "unknown"
    device_model: str  # e.g. "iPhone14,2"
    ios_version: str
    kernel_version: str
    panic_string: str  # panicString 段落
    raw_text: str


_RE_PRODUCT_PATTERNS = (
    re.compile(r"(?:Product|Hardware Model)\s*:\s*([^\n\"]+)", re.IGNORECASE),
    re.compile(r'"product"\s*:\s*"([^"]+)"', re.IGNORECASE),
    re.compile(r'"hardwareModel"\s*:\s*"([^"]+)"', re.IGNORECASE),
    re.compile(r"\bproduct\s*:\s*([A-Za-z]+\d+,\d+)", re.IGNORECASE),
)
_RE_OS_VERSION_PATTERNS = (
    re.compile(r"OS Version\s*:\s*([^\n\"]+)", re.IGNORECASE),
    re.compile(r'"os_version"\s*:\s*"([^"]+)"', re.IGNORECASE),
    re.compile(r'"build"\s*:\s*"([^"]+)"', re.IGNORECASE),
    re.compile(r"\bbuild\s*:\s*(iPhone OS[^\n,]+(?:\([^)]+\))?)", re.IGNORECASE),
)
_RE_KERNEL_PATTERNS = (
    re.compile(r"Kernel Version\s*:\s*([^\n\"]+)", re.IGNORECASE),
    re.compile(r'"kernel"\s*:\s*"([^"]+)"', re.IGNORECASE),
    re.compile(r"(xnu-[0-9][^,\n\"]*/RELEASE_[A-Z0-9_]+)", re.IGNORECASE),
)
_RE_PANIC_STRING_PATTERNS = (
    re.compile(r'panicString"\s*:\s*"([^"]+)"', re.IGNORECASE),
    re.compile(r"panicString[:\s]*(.*?)(?:\n\n|\Z)", re.IGNORECASE | re.DOTALL),
)


def _normalize_extracted_value(value: str) -> str:
    return value.replace(r"\/", "/").strip()


def _clean_ios_version(value: str) -> str:
    text = _normalize_extracted_value(value)
    if not text:
        return ""

    text = re.split(r"(?:\\r\\n|\\n|\\r|\r\n|\n|\r)", text, maxsplit=1)[0].strip()
    text = re.split(
        r"\b(?:Kernel(?:\s+Version)?|Fileset\s+Kernelcache|KernelCache|Debugger\s+message|panicString|panic)\b",
        text,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0].strip()
    return text.strip('",} ')


def _extract_field(patterns: tuple[re.Pattern[str], ...], text: str, default: str = "") -> str:
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            value = _normalize_extracted_value(match.group(1)).strip('",} ')
            if value:
                return value
    return default


def _classify_log(text: str) -> str:
    has_panic_string = "panicString" in text or "panic-string" in text
    has_panic_full = "panic-full" in text
    has_panic_base = "panic-base" in text or "AppleBaseband" in text
    has_jetsam = "JetsamEvent" in text

    if has_panic_string and has_panic_full:
        return "panic-full"
    if has_panic_string and not has_panic_full and not has_panic_base:
        # 有 panicString 但无明确标识，仍视为 panic-full
        return "panic-full"
    if has_panic_base:
        return "panic-base"
    if has_jetsam and not has_panic_string:
        return "JetsamEvent"
    return "unknown"


def parse_log(raw_text: str) -> ParsedLog:
    log_type = _classify_log(raw_text)
    device_model = _extract_field(_RE_PRODUCT_PATTERNS, raw_text)
    ios_version = _clean_ios_version(_extract_field(_RE_OS_VERSION_PATTERNS, raw_text))
    kernel_version = _extract_field(_RE_KERNEL_PATTERNS, raw_text)

    panic_string = _extract_field(_RE_PANIC_STRING_PATTERNS, raw_text)

    return ParsedLog(
        log_type=log_type,
        device_model=device_model,
        ios_version=ios_version,
        kernel_version=kernel_version,
        panic_string=panic_string,
        raw_text=raw_text,
    )
