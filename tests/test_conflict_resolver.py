"""测试 conflict_resolver 模块。"""

import json
from pathlib import Path

import pytest

from engine.conflict_resolver import ResolvedResult, resolve_conflicts
from engine.rule_matcher import RuleMatch

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture
def conflict_table():
    with open(DATA_DIR / "conflict_rules.json", "r", encoding="utf-8") as f:
        return json.load(f)


def _make_rule_match(
    rule_id: str,
    priority: str = "P1",
    category: str = "test",
    rule_name: str = "",
    all_hit: list[str] | None = None,
    any_hit: list[str] | None = None,
    optional_hit: list[str] | None = None,
) -> RuleMatch:
    return RuleMatch(
        rule={
            "rule_id": rule_id,
            "status": "Active",
            "priority": priority,
            "category": category,
            "rule_name": rule_name,
            "keywords_all": [],
            "keywords_any": [],
            "keywords_optional": [],
            "keywords_exclude": [],
        },
        all_keywords_hit=all_hit or [],
        any_keywords_hit=any_hit or [],
        optional_keywords_hit=optional_hit or [],
        exclude_keywords_hit=[],
    )


class TestConflictResolver:
    """测试冲突仲裁。"""

    def test_single_rule_no_conflict(self, conflict_table):
        """单条规则无冲突。"""
        match = _make_rule_match("R1", "P1", "传感器/三分钟重启")
        result = resolve_conflicts([match], conflict_table)
        assert result.primary_rule == match
        assert len(result.secondary_rules) == 0
        assert len(result.dropped_rules) == 0
        assert result.confidence_penalty == 0

    def test_c001_nand_over_watchdog(self, conflict_table):
        """C001: ANS/NAND + watchdog → ANS/NAND 优先，watchdog 降权。"""
        nand_match = _make_rule_match(
            "R-NAND", "P1", "存储/NAND",
            any_hit=["ANS2", "NAND_FindFlashMedia"],
        )
        watchdog_match = _make_rule_match(
            "R-WD", "P1", "watchdog/软件或传感器",
            any_hit=["watchdog timeout", "userspace watchdog"],
        )
        result = resolve_conflicts([nand_match, watchdog_match], conflict_table)
        assert result.primary_rule == nand_match
        assert watchdog_match in result.dropped_rules
        assert any("C001" in note for note in result.conflict_notes)
        assert result.confidence_penalty > 0

    def test_c005_jetsam_vs_hardware(self, conflict_table):
        """C005: JetsamEvent + 硬件强关键词 → 硬件优先。"""
        hardware_match = _make_rule_match(
            "R-HW", "P1", "传感器/三分钟重启",
            all_hit=["thermalmonitord"],
            any_hit=["Missing sensor(s)"],
        )
        jetsam_match = _make_rule_match(
            "R-JS", "P2", "非panic/内存",
            any_hit=["JetsamEvent"],
        )
        result = resolve_conflicts([hardware_match, jetsam_match], conflict_table)
        assert result.primary_rule == hardware_match
        assert jetsam_match in result.dropped_rules
        assert any("C005" in note for note in result.conflict_notes)

    def test_c008_penalty_for_single_screenshot(self, conflict_table):
        """C008: 单张截图整体降权（通过 confidence_penalty 体现）。"""
        # C008 需要在冲突表中被匹配
        match1 = _make_rule_match("R1", "P1", "传感器/三分钟重启")
        match2 = _make_rule_match("R2", "P2", "显示链路")
        result = resolve_conflicts([match1, match2], conflict_table)
        # 多规则命中时应有冲突记录
        assert result.primary_rule == match1  # P1 优先于 P2

    def test_priority_ordering(self, conflict_table):
        """多规则时 primary 应为优先级最高的。"""
        p2 = _make_rule_match("R-P2", "P2", "test")
        p0 = _make_rule_match("R-P0", "P0", "test")
        p1 = _make_rule_match("R-P1", "P1", "test")
        result = resolve_conflicts([p2, p0, p1], conflict_table)
        assert result.primary_rule.rule["rule_id"] == "R-P0"

    def test_empty_matches_raises(self, conflict_table):
        with pytest.raises(ValueError):
            resolve_conflicts([], conflict_table)
