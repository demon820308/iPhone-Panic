"""测试 rule_matcher 模块。"""

import pytest

from engine.keyword_extractor import KeywordHit
from engine.log_parser import ParsedLog
from engine.rule_matcher import RuleMatch, match_rules


def _make_parsed(log_type: str = "panic-full") -> ParsedLog:
    return ParsedLog(
        log_type=log_type,
        device_model="iPhone14,2",
        ios_version="17.0",
        kernel_version="23.0",
        panic_string="test panic",
        raw_text="test",
    )


def _make_hit(keyword: str, weight: int = 80, strength: str = "强") -> KeywordHit:
    return KeywordHit(
        keyword=keyword,
        matched_text=keyword,
        weight=weight,
        strength=strength,
        category="test",
    )


class TestRuleMatcher:
    """测试规则匹配逻辑。"""

    def test_active_only(self):
        """非 Active 规则应被跳过。"""
        rules = [
            {"rule_id": "R1", "status": "Draft", "priority": "P0",
             "keywords_all": [], "keywords_any": ["test"], "keywords_optional": [],
             "keywords_exclude": []},
        ]
        hits = [_make_hit("test")]
        result = match_rules(hits, _make_parsed(), rules)
        assert len(result) == 0

    def test_exclude_keyword_blocks(self):
        """keywords_exclude 命中时规则不匹配。"""
        rules = [
            {"rule_id": "R1", "status": "Active", "priority": "P0",
             "keywords_all": [], "keywords_any": ["thermalmonitord"],
             "keywords_optional": [], "keywords_exclude": ["JetsamEvent"]},
        ]
        hits = [_make_hit("thermalmonitord"), _make_hit("JetsamEvent")]
        result = match_rules(hits, _make_parsed(), rules)
        assert len(result) == 0

    def test_keywords_all_must_all_hit(self):
        """keywords_all 中的关键词必须全部命中。"""
        rules = [
            {"rule_id": "R1", "status": "Active", "priority": "P0",
             "keywords_all": ["thermalmonitord", "Missing sensor(s)"],
             "keywords_any": [], "keywords_optional": [],
             "keywords_exclude": []},
        ]
        # 只命中一个
        hits = [_make_hit("thermalmonitord")]
        result = match_rules(hits, _make_parsed(), rules)
        assert len(result) == 0

        # 全部命中
        hits = [_make_hit("thermalmonitord"), _make_hit("Missing sensor(s)")]
        result = match_rules(hits, _make_parsed(), rules)
        assert len(result) == 1

    def test_keywords_any_at_least_one(self):
        """keywords_any 至少命中一个。"""
        rules = [
            {"rule_id": "R1", "status": "Active", "priority": "P0",
             "keywords_all": [], "keywords_any": ["DCP PANIC", "MIPIDSI"],
             "keywords_optional": [], "keywords_exclude": []},
        ]
        hits = [_make_hit("DCP PANIC")]
        result = match_rules(hits, _make_parsed(), rules)
        assert len(result) == 1

    def test_keywords_any_none_hit(self):
        """keywords_any 一个都没命中时规则不匹配。"""
        rules = [
            {"rule_id": "R1", "status": "Active", "priority": "P0",
             "keywords_all": [], "keywords_any": ["DCP PANIC", "MIPIDSI"],
             "keywords_optional": [], "keywords_exclude": []},
        ]
        hits = [_make_hit("thermalmonitord")]
        result = match_rules(hits, _make_parsed(), rules)
        assert len(result) == 0

    def test_optional_keywords_recorded(self):
        """可选关键词命中应被记录。"""
        rules = [
            {"rule_id": "R1", "status": "Active", "priority": "P0",
             "keywords_all": [], "keywords_any": ["thermalmonitord"],
             "keywords_optional": ["sensor missing", "180 seconds"],
             "keywords_exclude": []},
        ]
        hits = [_make_hit("thermalmonitord"), _make_hit("sensor missing")]
        result = match_rules(hits, _make_parsed(), rules)
        assert len(result) == 1
        assert "sensor missing" in result[0].optional_keywords_hit

    def test_priority_sorting(self):
        """结果应按 priority 排序。"""
        rules = [
            {"rule_id": "R-P2", "status": "Active", "priority": "P2",
             "keywords_all": [], "keywords_any": ["test"], "keywords_optional": [],
             "keywords_exclude": []},
            {"rule_id": "R-P0", "status": "Active", "priority": "P0",
             "keywords_all": [], "keywords_any": ["test"], "keywords_optional": [],
             "keywords_exclude": []},
            {"rule_id": "R-P1", "status": "Active", "priority": "P1",
             "keywords_all": [], "keywords_any": ["test"], "keywords_optional": [],
             "keywords_exclude": []},
        ]
        hits = [_make_hit("test")]
        result = match_rules(hits, _make_parsed(), rules)
        assert len(result) == 3
        assert result[0].rule["rule_id"] == "R-P0"
        assert result[1].rule["rule_id"] == "R-P1"
        assert result[2].rule["rule_id"] == "R-P2"

    def test_no_match_empty_rules(self):
        hits = [_make_hit("test")]
        result = match_rules(hits, _make_parsed(), [])
        assert len(result) == 0

    def test_real_rule_thermalmonitord(self, keyword_table=None):
        """用真实规则测试 thermalmonitord + Missing sensor 匹配。"""
        import json
        from pathlib import Path

        data_dir = Path(__file__).resolve().parents[1] / "data"
        with open(data_dir / "rules_v2.json", "r", encoding="utf-8") as f:
            rules = json.load(f)
        with open(data_dir / "keyword_weights.json", "r", encoding="utf-8") as f:
            kw_table = json.load(f)

        from engine.keyword_extractor import extract_keywords

        text = "thermalmonitord Missing sensor(s): PRS0 watchdog timeout 180 seconds"
        parsed = ParsedLog(
            log_type="panic-full",
            device_model="iPhone14,2",
            ios_version="17.0",
            kernel_version="23.0",
            panic_string="thermalmonitord Missing sensor(s): PRS0",
            raw_text=text,
        )
        hits = extract_keywords(text, kw_table)
        result = match_rules(hits, parsed, rules)
        # 应该有至少一条规则命中
        assert len(result) > 0
        # 最高优先级应该是 P0 或 P1
        assert result[0].rule["priority"] in ("P0", "P1")

    def test_special_conditions_do_not_create_unconditional_match(self):
        """特殊条件语句应被视为自动通过。"""
        rules = [
            {"rule_id": "R1", "status": "Active", "priority": "P0",
             "keywords_all": ["不含 panicString"],  # 特殊条件
             "keywords_any": ["JetsamEvent"],
             "keywords_optional": [],
             "keywords_exclude": ["panic-full"]},
        ]
        hits = [_make_hit("JetsamEvent")]
        result = match_rules(hits, _make_parsed("JetsamEvent"), rules)
        assert len(result) == 0
