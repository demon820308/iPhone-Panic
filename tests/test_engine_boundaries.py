"""Boundary and acceptance-oriented engine tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from engine.diagnosis_engine import DiagnosisEngine

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture
def engine():
    return DiagnosisEngine(data_dir=str(DATA_DIR) + "/")


class TestEngineBoundaries:
    @pytest.mark.asyncio
    async def test_empty_input_returns_unknown_and_low_confidence(self, engine):
        result = await engine.diagnose("")
        assert result.parsed_log.log_type == "unknown"
        assert result.confidence.label == "低"
        assert result.confidence.score < 50

    @pytest.mark.asyncio
    async def test_english_noise_returns_no_real_match(self, engine):
        result = await engine.diagnose("hello world random text")
        assert result.parsed_log.log_type == "unknown"
        assert result.resolved.primary_rule.rule["rule_id"] == "NO-MATCH"
        assert result.confidence.label == "低"

    @pytest.mark.asyncio
    async def test_plain_chinese_description_does_not_force_panic_match(self, engine):
        result = await engine.diagnose("手机每3分钟重启一次")
        assert result.parsed_log.log_type == "unknown"
        assert result.resolved.primary_rule.rule["rule_id"] == "NO-MATCH"
        assert result.confidence.label == "低"

    @pytest.mark.asyncio
    async def test_jetsam_log_maps_to_input_recognition_rule(self, engine):
        text = "\n".join(
            [
                "JetsamEvent 2024-01-01",
                "Hardware Model: iPhone12,1",
                "memory status: under pressure",
                "AppName: Safari",
                "coalition: com.apple.webcontent",
            ]
        )
        result = await engine.diagnose(text)
        assert result.parsed_log.log_type == "JetsamEvent"
        assert result.resolved.primary_rule.rule["rule_id"] == "V2-R0001"

    @pytest.mark.asyncio
    async def test_thermal_path_prioritizes_sensor_rule(self, engine):
        text = "\n".join(
            [
                "Incident Identifier: QA2-THERMAL",
                "Hardware Model: iPhone14,2",
                "panicString: userspace watchdog timeout: thermalmonitord",
                "Missing sensor(s): PRS0",
                "180 seconds since last successful checkin",
            ]
        )
        result = await engine.diagnose(text)
        assert result.resolved.primary_rule.rule["rule_id"] in {"V2-R0009", "V2-R0010"}
        assert "传感器" in result.resolved.primary_rule.rule["category"]
        assert result.confidence.score >= 75

    @pytest.mark.asyncio
    async def test_dcp_path_prioritizes_display_rule(self, engine):
        text = "panicString: DCP PANIC: MIPIDSI\nAppleDCPSynopsysMIPIDSIController"
        result = await engine.diagnose(text)
        assert "显示" in result.resolved.primary_rule.rule["category"] or "DCP" in result.resolved.primary_rule.rule["category"]

    @pytest.mark.asyncio
    async def test_nand_watchdog_conflict_prefers_storage(self, engine):
        text = "panicString: ANS2 NAND_FindFlashMedia Unexpected link down userspace watchdog timeout"
        result = await engine.diagnose(text)
        primary = result.resolved.primary_rule.rule
        assert any(token in primary["rule_name"] for token in ("ANS", "NAND", "存储"))
        assert result.confidence.score >= 75

    @pytest.mark.asyncio
    async def test_ocr_variants_are_normalized(self, engine):
        result = await engine.diagnose("panicString: therrnalmonitord rnissing sensor")
        keywords = {item.keyword for item in result.keyword_hits}
        assert "thermalmonitord" in keywords
        assert "Missing sensor(s)" in keywords
