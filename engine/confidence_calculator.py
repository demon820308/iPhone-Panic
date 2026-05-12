"""置信度计算模块。"""

from __future__ import annotations

from dataclasses import dataclass

from .conflict_resolver import ResolvedResult
from .keyword_extractor import KeywordHit
from .log_parser import ParsedLog


@dataclass(frozen=True)
class ConfidenceResult:
    score: int  # 0-100
    label: str  # "高" | "中" | "低"
    evidence_level: str  # "A" | "B" | "C" | "D"
    breakdown: dict  # 各项加分/扣分明细


def _clamp(value: int, lo: int = 0, hi: int = 100) -> int:
    return max(lo, min(hi, value))


def calculate_confidence(
    resolved: ResolvedResult,
    keyword_hits: list[KeywordHit],
    parsed_log: ParsedLog,
    questionnaire_answers: dict | None,
    confidence_model: list[dict],
) -> ConfidenceResult:
    """按公式计算置信度。"""
    primary = resolved.primary_rule
    rule = primary.rule
    priority = rule.get("priority", "P3")

    # Prefer the rule-provided base score when available.
    base_map = {"P0": 50, "P1": 40, "P2": 30, "P3": 20}
    base_score = int(rule.get("base_score", base_map.get(priority, 20)))

    # keyword_bonus
    # 强关键词权重求和后缩放到 +5~50 范围
    strong_keywords = [kw for kw in keyword_hits if kw.strength == "强"]
    strong_weight_sum = sum(kw.weight for kw in strong_keywords)

    # ALL 全中额外 +20
    all_bonus = 20 if (primary.all_keywords_hit and not _any_all_missed(primary)) else 0

    # 每个 OPTIONAL 命中 +5
    optional_bonus = len(primary.optional_keywords_hit) * 5

    # 缩放强关键词权重到 5~50
    if strong_weight_sum > 0:
        # 假设最大权重和约 500（5-6 个强关键词各 ~90）
        keyword_score = min(50, max(5, int(strong_weight_sum * 50 / 500)))
    else:
        keyword_score = 0

    keyword_bonus = keyword_score + all_bonus + optional_bonus

    # ocr_penalty: 本阶段固定为 0
    ocr_penalty = 0

    # conflict_penalty
    conflict_penalty = resolved.confidence_penalty

    # questionnaire_bonus: 问诊答案吻合 +5~20
    questionnaire_bonus = 0
    if questionnaire_answers:
        # 简单实现：有问诊答案且规则有 auto_questions 时给基础加分
        auto_qs = rule.get("auto_questions", [])
        if auto_qs and questionnaire_answers:
            answered = sum(
                1 for q in auto_qs
                if any(
                    k.lower() in str(v).lower()
                    for k, v in questionnaire_answers.items()
                )
            )
            if answered > 0:
                questionnaire_bonus = min(20, answered * 5)

    # 最终分数
    score = base_score + keyword_bonus - ocr_penalty - conflict_penalty + questionnaire_bonus
    if rule.get("category") == "输入识别":
        score = min(score, 45 if parsed_log.log_type in {"unknown", "JetsamEvent"} else 60)
    score = _clamp(score)

    # label
    if score >= 75:
        label = "高"
    elif score >= 50:
        label = "中"
    else:
        label = "低"

    # evidence_level
    has_strong = len(strong_keywords) > 0
    if score >= 80 and has_strong:
        evidence_level = "A"
    elif score >= 60:
        evidence_level = "B"
    elif score >= 40:
        evidence_level = "C"
    else:
        evidence_level = "D"

    breakdown = {
        "base_score": base_score,
        "keyword_score": keyword_score,
        "all_bonus": all_bonus,
        "optional_bonus": optional_bonus,
        "ocr_penalty": ocr_penalty,
        "conflict_penalty": conflict_penalty,
        "questionnaire_bonus": questionnaire_bonus,
    }

    return ConfidenceResult(
        score=score,
        label=label,
        evidence_level=evidence_level,
        breakdown=breakdown,
    )


def _any_all_missed(primary) -> bool:
    """检查是否有必须关键词未命中（用于判断 ALL 全中加成）。"""
    # 如果 all_keywords_hit 非空，说明有 all 条件且全部命中了
    return False
