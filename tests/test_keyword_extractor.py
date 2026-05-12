"""测试 keyword_extractor 模块。"""

import json
from pathlib import Path

import pytest

from engine.keyword_extractor import KeywordHit, extract_keywords

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture
def keyword_table():
    with open(DATA_DIR / "keyword_weights.json", "r", encoding="utf-8") as f:
        return json.load(f)


class TestKeywordExtractor:
    """测试关键词标准名和 OCR 变体识别。"""

    def test_standard_keyword_match(self, keyword_table):
        text = "userspace watchdog timeout: thermalmonitord Missing sensor(s): PRS0"
        hits = extract_keywords(text, keyword_table)
        keywords = {h.keyword for h in hits}
        assert "thermalmonitord" in keywords
        assert "Missing sensor(s)" in keywords
        assert "PRS0/Prs0" in keywords

    def test_ocr_variant_match(self, keyword_table):
        """OCR 变体应能匹配到标准名。"""
        # therrnalmonitord 是 thermalmonitord 的 OCR 变体
        text = "userspace watchdog timeout: therrnalmonitord"
        hits = extract_keywords(text, keyword_table)
        keywords = {h.keyword for h in hits}
        assert "thermalmonitord" in keywords

    def test_case_insensitive(self, keyword_table):
        text = "THERMALMONITORD missing SENSOR(S)"
        hits = extract_keywords(text, keyword_table)
        keywords = {h.keyword for h in hits}
        assert "thermalmonitord" in keywords

    def test_no_duplicate_keywords(self, keyword_table):
        """同一关键词只记一次。"""
        text = "thermalmonitord and thermalmonitord again"
        hits = extract_keywords(text, keyword_table)
        thermal_hits = [h for h in hits if h.keyword == "thermalmonitord"]
        assert len(thermal_hits) == 1

    def test_keyword_hit_fields(self, keyword_table):
        text = "thermalmonitord Missing sensor(s): PRS0"
        hits = extract_keywords(text, keyword_table)
        thermal = next(h for h in hits if h.keyword == "thermalmonitord")
        assert thermal.weight == 85
        assert thermal.strength == "强"
        assert thermal.category == "传感器/三分钟重启"

    def test_weak_keyword(self, keyword_table):
        text = "JetsamEvent memory pressure"
        hits = extract_keywords(text, keyword_table)
        jetsam = next((h for h in hits if h.keyword == "JetsamEvent"), None)
        assert jetsam is not None
        assert jetsam.strength == "弱"

    def test_no_match(self, keyword_table):
        text = "completely unrelated text with no keywords"
        hits = extract_keywords(text, keyword_table)
        assert len(hits) == 0

    def test_multiple_categories(self, keyword_table):
        text = "thermalmonitord DCP PANIC ANS2 AppleBaseband"
        hits = extract_keywords(text, keyword_table)
        categories = {h.category for h in hits}
        assert len(categories) >= 3

    def test_all_27_keywords_count(self, keyword_table):
        """确认关键词表有 26+ 个条目。"""
        assert len(keyword_table) >= 26

    def test_smc_panic_ocr_variant(self, keyword_table):
        """SIVIC 是 SMC PANIC 的 OCR 变体。"""
        text = "SIVIC detected in log"
        hits = extract_keywords(text, keyword_table)
        keywords = {h.keyword for h in hits}
        assert "SMC PANIC" in keywords
