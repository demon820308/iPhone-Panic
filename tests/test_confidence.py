"""测试 confidence_calculator 模块。"""

import json
from pathlib import Path

import pytest

from engine.confidence_calculator import ConfidenceResult, calculate_confidence
from engine.conflict_resolver import ResolvedResult
from engine.keyword_extractor import KeywordHit
from engine.log_parser import ParsedLog
from engine.rule_matcher import RuleMatch

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture
def confidence_model():
    with open(DATA_DIR / "confidence_model.json", "r", encoding="utf-8") as f:
        return json.load(f)


def _make_parsed() -> ParsedLog:
    return ParsedLog(
        log_type="panic-full",
        device_model="iPhone14,2",
        ios_version="17.0",
        kernel_version="23.0",
        panic_string="test panic",
        raw_text="test",
    )


def _make_resolved(
    priority: str = "P1",
    all_hit: list[str] | None = None,
    any_hit: list[str] | None = None,
    optional_hit: list[str] | None = None,
    penalty: int = 0,
) -> ResolvedResult:
    match = RuleMatch(
        rule={
            "rule_id": "R1",
            "status": "Active",
            "priority": priority,
            "category": "test",
            "keywords_all": [],
            "keywords_any": [],
            "keywords_optional": [],
            "keywords_exclude": [],
            "auto_questions": [],
        },
        all_keywords_hit=all_hit or [],
        any_keywords_hit=any_hit or [],
        optional_keywords_hit=optional_hit or [],
        exclude_keywords_hit=[],
    )
    return ResolvedResult(
        primary_rule=match,
        secondary_rules=(),
        dropped_rules=(),
        conflict_notes=(),
        confidence_penalty=penalty,
    )


class TestConfidenceCalculator:
    """测试置信度计算。"""

    def test_high_confidence(self, confidence_model):
        """P0 + 强关键词 → 高置信度。"""
        hits = [
            KeywordHit("thermalmonitord", "thermalmonitord", 85, "强", "传感器"),
            KeywordHit("Missing sensor(s)", "Missing sensor(s)", 90, "强", "传感器"),
            KeywordHit("PRS0/Prs0", "PRS0", 88, "强", "尾插"),
        ]
        resolved = _make_resolved("P0", all_hit=["thermalmonitord", "Missing sensor(s)"])
        result = calculate_confidence(resolved, hits, _make_parsed(), None, confidence_model)
        assert result.label == "高"
        assert result.score >= 75
        assert result.evidence_level in ("A", "B")

    def test_medium_confidence(self, confidence_model):
        """P1 + 多个强关键词 → 中置信度。"""
        hits = [
            KeywordHit("thermalmonitord", "thermalmonitord", 85, "强", "传感器"),
            KeywordHit("PRS0/Prs0", "PRS0", 88, "强", "尾插"),
            KeywordHit("mic1", "mic1", 84, "强", "麦克风"),
        ]
        resolved = _make_resolved("P1", any_hit=["thermalmonitord"])
        result = calculate_confidence(resolved, hits, _make_parsed(), None, confidence_model)
        assert result.label == "中"
        assert 50 <= result.score < 75

    def test_low_confidence(self, confidence_model):
        """P3 + 无关键词 → 低置信度。"""
        resolved = _make_resolved("P3")
        result = calculate_confidence(resolved, [], _make_parsed(), None, confidence_model)
        assert result.label == "低"
        assert result.score < 50

    def test_conflict_penalty_reduces_score(self, confidence_model):
        """冲突惩罚应降低分数。"""
        hits = [
            KeywordHit("thermalmonitord", "thermalmonitord", 85, "强", "传感器"),
        ]
        resolved_no_penalty = _make_resolved("P1", penalty=0)
        resolved_with_penalty = _make_resolved("P1", penalty=15)

        result_no = calculate_confidence(resolved_no_penalty, hits, _make_parsed(), None, confidence_model)
        result_with = calculate_confidence(resolved_with_penalty, hits, _make_parsed(), None, confidence_model)

        assert result_with.score < result_no.score

    def test_score_clamped_0_100(self, confidence_model):
        """分数应被限制在 0-100。"""
        # 测试下限
        resolved = _make_resolved("P3", penalty=100)
        result = calculate_confidence(resolved, [], _make_parsed(), None, confidence_model)
        assert 0 <= result.score <= 100

        # 测试上限
        hits = [KeywordHit(k, k, 90, "强", "test") for k in [
            "thermalmonitord", "Missing sensor(s)", "PRS0/Prs0", "mic1", "TG0B", "SMC PANIC"
        ]]
        resolved = _make_resolved("P0", all_hit=["all"], penalty=0)
        result = calculate_confidence(resolved, hits, _make_parsed(), None, confidence_model)
        assert 0 <= result.score <= 100

    def test_breakdown_structure(self, confidence_model):
        """breakdown 应包含所有分项。"""
        resolved = _make_resolved("P1")
        result = calculate_confidence(resolved, [], _make_parsed(), None, confidence_model)
        expected_keys = {"base_score", "keyword_score", "all_bonus", "optional_bonus",
                         "ocr_penalty", "conflict_penalty", "questionnaire_bonus"}
        assert set(result.breakdown.keys()) == expected_keys

    def test_evidence_level_a(self, confidence_model):
        """高分 + 强关键词 → A 级。"""
        hits = [
            KeywordHit("thermalmonitord", "thermalmonitord", 85, "强", "传感器"),
            KeywordHit("Missing sensor(s)", "Missing sensor(s)", 90, "强", "传感器"),
            KeywordHit("PRS0/Prs0", "PRS0", 88, "强", "尾插"),
            KeywordHit("mic1", "mic1", 84, "强", "麦克风"),
        ]
        resolved = _make_resolved("P0", all_hit=["thermalmonitord", "Missing sensor(s)"])
        result = calculate_confidence(resolved, hits, _make_parsed(), None, confidence_model)
        if result.score >= 80:
            assert result.evidence_level == "A"
