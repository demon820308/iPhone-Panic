"""Rule matching for extracted keywords and parsed logs."""

from __future__ import annotations

from dataclasses import dataclass

from .keyword_extractor import KeywordHit
from .log_parser import ParsedLog

_SPECIAL_MARKERS = frozenset({"不含", "同一关键词", ">=2次", "近30天", "仅单次", "用户问卷命中"})


def _is_special_condition(keyword: str) -> bool:
    if keyword in ("无", ""):
        return True
    return any(marker in keyword for marker in _SPECIAL_MARKERS)


def _normalize_keyword(kw: str) -> str:
    return kw.strip().lower()


def _matches_raw_text(keyword: str, parsed_log: ParsedLog) -> bool:
    normalized = _normalize_keyword(keyword)
    if not normalized:
        return False
    return normalized in parsed_log.raw_text.lower()


def _evaluate_special_condition(keyword: str, parsed_log: ParsedLog) -> bool:
    normalized = _normalize_keyword(keyword)
    if normalized in ("", "无"):
        return False
    if "panicstring" in normalized and "不含" in normalized:
        return not parsed_log.panic_string
    if normalized == "panic-full":
        return parsed_log.log_type == "panic-full"
    if normalized == "panic-base":
        return parsed_log.log_type == "panic-base"
    if normalized == "jetsamevent":
        return parsed_log.log_type == "JetsamEvent"
    return False


def _keyword_matches(keyword: str, keyword_set: set[str], parsed_log: ParsedLog) -> bool:
    if _is_special_condition(keyword):
        return _evaluate_special_condition(keyword, parsed_log)
    normalized = _normalize_keyword(keyword)
    return normalized in keyword_set or _matches_raw_text(keyword, parsed_log)


def match_rules(
    extracted_keywords: list[KeywordHit],
    parsed_log: ParsedLog,
    rules: list[dict],
) -> list["RuleMatch"]:
    keyword_set = {_normalize_keyword(kw.keyword) for kw in extracted_keywords}
    for kw in extracted_keywords:
        keyword_set.add(_normalize_keyword(kw.matched_text))

    results: list[RuleMatch] = []

    for rule in rules:
        if rule.get("status") != "Active":
            continue

        exclude_list = rule.get("keywords_exclude", [])
        exclude_hit = [kw for kw in exclude_list if _keyword_matches(kw, keyword_set, parsed_log)]
        if exclude_hit:
            continue

        all_list = [kw for kw in rule.get("keywords_all", []) if kw]
        all_hit: list[str] = []
        if all_list:
            for kw in all_list:
                if _keyword_matches(kw, keyword_set, parsed_log):
                    all_hit.append(kw)
            if len(all_hit) != len(all_list):
                continue

        any_list = [kw for kw in rule.get("keywords_any", []) if kw]
        any_hit = [kw for kw in any_list if _keyword_matches(kw, keyword_set, parsed_log)]
        if any_list and not any_hit:
            continue

        # Rules that only contain unsupported special markers should not match everything.
        if not all_list and not any_list:
            continue

        optional_list = [kw for kw in rule.get("keywords_optional", []) if kw]
        optional_hit = [kw for kw in optional_list if _keyword_matches(kw, keyword_set, parsed_log)]

        results.append(
            RuleMatch(
                rule=rule,
                all_keywords_hit=all_hit,
                any_keywords_hit=any_hit,
                optional_keywords_hit=optional_hit,
                exclude_keywords_hit=[],
            )
        )

    priority_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    results.sort(
        key=lambda r: (
            priority_order.get(r.rule.get("priority", "P3"), 99),
            -int(r.rule.get("base_score", 0)),
            -(len(r.all_keywords_hit) + len(r.any_keywords_hit) + len(r.optional_keywords_hit)),
        )
    )
    return results


@dataclass(frozen=True)
class RuleMatch:
    rule: dict
    all_keywords_hit: list[str]
    any_keywords_hit: list[str]
    optional_keywords_hit: list[str]
    exclude_keywords_hit: list[str]
