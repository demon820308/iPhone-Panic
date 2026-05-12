"""AI integration tests for the diagnosis engine."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from engine.diagnosis_engine import DiagnosisEngine
from engine.llm_service import LLMService

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture
def engine():
    return DiagnosisEngine(data_dir=str(DATA_DIR) + "/")


@pytest.fixture
def disabled_llm():
    return LLMService(provider="deepseek", api_key="test-key", model="deepseek-chat", enabled=False)


@pytest.fixture
def enabled_llm():
    return LLMService(provider="deepseek", api_key="test-key", model="deepseek-chat")


class TestEngineAiIntegration:
    @pytest.mark.asyncio
    async def test_use_ai_false_skips_ai_even_when_llm_enabled(self, enabled_llm):
        enabled_llm.diagnose_fallback = AsyncMock(side_effect=AssertionError("AI fallback should be skipped"))
        enabled_llm.generate_report = AsyncMock(side_effect=AssertionError("AI report should be skipped"))

        engine = DiagnosisEngine(data_dir=str(DATA_DIR) + "/", llm_service=enabled_llm)
        result = await engine.diagnose("鎵嬫満鎬绘槸閲嶅惎", use_ai=False)

        assert result.ai_fallback_used is False
        assert result.ai_report_used is False
        assert enabled_llm.diagnose_fallback.await_count == 0
        assert enabled_llm.generate_report.await_count == 0
        assert result.report.content

    @pytest.mark.asyncio
    async def test_disabled_llm_falls_back_to_rules_and_templates(self, disabled_llm):
        disabled_llm.diagnose_fallback = AsyncMock(side_effect=AssertionError("LLM should not be used"))
        disabled_llm.generate_report = AsyncMock(side_effect=AssertionError("LLM should not be used"))

        engine = DiagnosisEngine(data_dir=str(DATA_DIR) + "/", llm_service=disabled_llm)
        result = await engine.diagnose("hello world random text")

        assert result.ai_fallback_used is False
        assert result.ai_report_used is False
        assert result.resolved.primary_rule.rule["rule_id"] == "NO-MATCH"
        assert result.report.content

    @pytest.mark.asyncio
    async def test_high_confidence_path_skips_ai_fallback(self, enabled_llm):
        enabled_llm.diagnose_fallback = AsyncMock(return_value={"category": "should-not-be-used"})
        enabled_llm.generate_report = AsyncMock(return_value="AI report")

        engine = DiagnosisEngine(data_dir=str(DATA_DIR) + "/", llm_service=enabled_llm)
        result = await engine.diagnose(
            """Incident Identifier: QA5-THERMAL
Hardware Model: iPhone14,2
panicString: userspace watchdog timeout: thermalmonitord
Missing sensor(s): PRS0
service returned not alive"""
        )

        assert result.confidence.score >= 70
        assert enabled_llm.diagnose_fallback.await_count == 0
        assert result.ai_fallback_used is False
        assert result.report.content

    @pytest.mark.asyncio
    async def test_low_confidence_path_uses_ai_and_ai_report(self, enabled_llm):
        enabled_llm.diagnose_fallback = AsyncMock(
            return_value={
                "category": "系统重启/不稳定",
                "primary_suspect": "系统服务或供电链路",
                "secondary_suspect": "异常进程、内核 watchdog 或电源管理",
                "reasoning": "手机总是重启，优先按重启链路排查。",
                "risk_level": "中",
                "confidence_note": "推断合理",
            }
        )
        enabled_llm.generate_report = AsyncMock(return_value="AI polished report")

        engine = DiagnosisEngine(data_dir=str(DATA_DIR) + "/", llm_service=enabled_llm)
        result = await engine.diagnose("手机总是重启")

        assert enabled_llm.diagnose_fallback.await_count == 1
        assert enabled_llm.generate_report.await_count == 1
        assert result.ai_fallback_used is True
        assert result.ai_report_used is True
        assert result.resolved.primary_rule.rule["category"] == "系统重启/不稳定"
        assert result.report.content == "AI polished report"

    @pytest.mark.asyncio
    async def test_ai_timeout_degrades_to_template(self, enabled_llm):
        enabled_llm.diagnose_fallback = AsyncMock(side_effect=TimeoutError("timeout"))
        enabled_llm.generate_report = AsyncMock(side_effect=TimeoutError("timeout"))

        engine = DiagnosisEngine(data_dir=str(DATA_DIR) + "/", llm_service=enabled_llm)
        result = await engine.diagnose("手机总是重启")

        assert result.ai_fallback_used is False
        assert result.ai_report_used is False
        assert result.report.content
        assert "AI" not in result.report.content or "polished" not in result.report.content
