"""Conflict resolution for multiple matched rules."""

from __future__ import annotations

from dataclasses import dataclass

from .rule_matcher import RuleMatch


@dataclass(frozen=True)
class ResolvedResult:
    primary_rule: RuleMatch
    secondary_rules: tuple[RuleMatch, ...]
    dropped_rules: tuple[RuleMatch, ...]
    conflict_notes: tuple[str, ...]
    confidence_penalty: int


def _has_keyword(rule_match: RuleMatch, *keywords: str) -> bool:
    hit_text = [
        k.lower()
        for k in (rule_match.all_keywords_hit + rule_match.any_keywords_hit + rule_match.optional_keywords_hit)
    ]
    rule_name = rule_match.rule.get("rule_name", "").lower()
    category = rule_match.rule.get("category", "").lower()

    for keyword in keywords:
        keyword_lower = keyword.lower()
        if any(keyword_lower in value for value in hit_text):
            return True
        if keyword_lower in rule_name or keyword_lower in category:
            return True
    return False


def _is_watchdog(rule_match: RuleMatch) -> bool:
    return _has_keyword(rule_match, "watchdog", "userspace watchdog")


def _is_nand_ans(rule_match: RuleMatch) -> bool:
    return _has_keyword(rule_match, "ANS2", "NAND", "NAND_FindFlashMedia", "Unexpected link down")


def _is_dcp(rule_match: RuleMatch) -> bool:
    return _has_keyword(rule_match, "DCP PANIC", "MIPIDSI", "iomfb")


def _is_hardware_strong(rule_match: RuleMatch) -> bool:
    strong_keywords = [
        "thermalmonitord",
        "Missing sensor",
        "PRS0",
        "mic1",
        "TG0B",
        "SMC PANIC",
        "DCP PANIC",
        "MIPIDSI",
        "ANS2",
        "NAND",
        "AppleBaseband",
        "i2c",
        "AOP PANIC",
        "AppleSocHot",
    ]
    return _has_keyword(rule_match, *strong_keywords)


def _is_jetsam(rule_match: RuleMatch) -> bool:
    return _has_keyword(rule_match, "JetsamEvent")


def _is_baseband(rule_match: RuleMatch) -> bool:
    return _has_keyword(rule_match, "panic-base", "AppleBaseband", "baseband")


def _is_wifi_pcie(rule_match: RuleMatch) -> bool:
    return _has_keyword(rule_match, "AppleBCMWLAN", "PCIe", "Wi-Fi")


def _is_meta_rule(rule_match: RuleMatch) -> bool:
    return rule_match.rule.get("category", "") in {"输入识别", "安全策略"}


def resolve_conflicts(matches: list[RuleMatch], conflict_table: list[dict]) -> ResolvedResult:
    if not matches:
        raise ValueError("At least one matched rule is required")

    if len(matches) == 1:
        return ResolvedResult(
            primary_rule=matches[0],
            secondary_rules=(),
            dropped_rules=(),
            conflict_notes=(),
            confidence_penalty=0,
        )

    notes: list[str] = []
    penalty = 0
    dropped: list[RuleMatch] = []
    secondary: list[RuleMatch] = []

    nand_rules = [match for match in matches if _is_nand_ans(match)]
    watchdog_rules = [match for match in matches if _is_watchdog(match)]
    dcp_rules = [match for match in matches if _is_dcp(match)]
    jetsam_rules = [match for match in matches if _is_jetsam(match)]
    hardware_rules = [match for match in matches if _is_hardware_strong(match)]
    baseband_rules = [match for match in matches if _is_baseband(match)]
    wifi_rules = [match for match in matches if _is_wifi_pcie(match)]

    if nand_rules and watchdog_rules:
        notes.append("C001: ANS/NAND 优先，watchdog 规则降权")
        for match in watchdog_rules:
            if match not in dropped:
                dropped.append(match)
                penalty += 5

    if jetsam_rules and hardware_rules:
        notes.append("C005: JetsamEvent 仅作辅助说明，硬件规则优先")
        for match in jetsam_rules:
            if match not in dropped:
                dropped.append(match)
                penalty += 3

    if baseband_rules and wifi_rules:
        notes.append("C004: 基带方向优先，泛 PCIe/Wi-Fi 规则降级为辅助")
        for match in wifi_rules:
            if match not in dropped and match not in baseband_rules and match not in secondary:
                secondary.append(match)

    thermal_rules = [match for match in matches if _has_keyword(match, "thermalmonitord")]
    if thermal_rules and dcp_rules:
        notes.append("C003: thermalmonitord 与 DCP 并存，优先保留更具体规则")

    active_matches = [match for match in matches if match not in dropped]
    if not active_matches:
        active_matches = [matches[0]]
        notes.append("所有规则均被冲突处理降级，回退到首条匹配规则")

    diagnosis_matches = [match for match in active_matches if not _is_meta_rule(match)]
    meta_matches = [match for match in active_matches if _is_meta_rule(match)]
    if diagnosis_matches and meta_matches:
        notes.append("META: 输入识别/安全策略规则仅作辅助，不作为主诊断")
        for match in meta_matches:
            if match not in secondary:
                secondary.append(match)
        active_matches = diagnosis_matches

    priority_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    active_matches.sort(
        key=lambda match: (
            priority_order.get(match.rule.get("priority", "P3"), 99),
            -int(match.rule.get("base_score", 0)),
        )
    )

    primary = active_matches[0]
    remaining = [match for match in active_matches[1:] if match not in secondary]

    return ResolvedResult(
        primary_rule=primary,
        secondary_rules=tuple(secondary + remaining),
        dropped_rules=tuple(dropped),
        conflict_notes=tuple(notes),
        confidence_penalty=penalty,
    )
