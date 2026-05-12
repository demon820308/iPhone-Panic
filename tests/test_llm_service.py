"""Tests for engine/llm_service.py."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from engine.llm_service import (
    DEFAULT_TIMEOUT_SECONDS,
    FALLBACK_SYSTEM_PROMPT,
    LLMService,
    REPORT_SYSTEM_PROMPT,
    build_rules_summary,
)


@pytest.fixture
def llm_service() -> LLMService:
    return LLMService(
        provider="deepseek",
        api_key="test-key",
        model="deepseek-chat",
    )


@pytest.fixture
def custom_llm_service() -> LLMService:
    return LLMService(
        provider="custom",
        api_key="test-key",
        model="my-model",
        base_url="https://custom.api.com/v1",
        timeout_seconds=12.5,
    )


class TestProviderPresets:
    def test_deepseek_url(self, llm_service: LLMService):
        assert llm_service.config.base_url == "https://api.deepseek.com/v1"
        assert llm_service.config.timeout_seconds == DEFAULT_TIMEOUT_SECONDS

    def test_openai_url(self):
        svc = LLMService(provider="openai", api_key="k", model="gpt-4o-mini")
        assert svc.config.base_url == "https://api.openai.com/v1"

    def test_qwen_url(self):
        svc = LLMService(provider="qwen", api_key="k", model="qwen-plus")
        assert svc.config.base_url == "https://dashscope.aliyuncs.com/compatible-mode/v1"

    def test_custom_url(self, custom_llm_service: LLMService):
        assert custom_llm_service.config.base_url == "https://custom.api.com/v1"
        assert custom_llm_service.config.timeout_seconds == 12.5

    def test_custom_provider_without_url(self):
        svc = LLMService(provider="unknown", api_key="k", model="m")
        assert svc.config.base_url == ""

    def test_disabled_service_exposes_flag(self):
        svc = LLMService(provider="deepseek", api_key="k", model="m", enabled=False)
        assert svc.enabled is False


class TestChat:
    @pytest.mark.asyncio
    async def test_chat_returns_content(self, llm_service: LLMService):
        with patch.object(llm_service, "_call_api", new_callable=AsyncMock) as mock_call:
            mock_call.return_value = "Hello from LLM"
            result = await llm_service.chat("system", "user")
            assert result == "Hello from LLM"
            mock_call.assert_awaited_once()


class TestDiagnoseFallback:
    @pytest.mark.asyncio
    async def test_parses_json_from_markdown_block(self, llm_service: LLMService):
        ai_response = (
            "```json\n"
            '{"category": "传感器/热管理", "primary_suspect": "尾插排线", "secondary_suspect": "电池", '
            '"reasoning": "thermalmonitord + PRS0", "risk_level": "高", "confidence_note": "very clear"}\n'
            "```"
        )
        with patch.object(llm_service, "chat", new_callable=AsyncMock) as mock_chat:
            mock_chat.return_value = ai_response
            result = await llm_service.diagnose_fallback(
                "thermalmonitord Missing sensor(s): PRS0",
                type("ParsedLog", (), {"device_model": "iPhone 15", "ios_version": "17.4"})(),
                [],
            )
            assert result["category"] == "传感器/热管理"
            assert result["primary_suspect"] == "尾插排线"
            assert result["risk_level"] == "高"

    @pytest.mark.asyncio
    async def test_returns_heuristic_fallback_on_llm_error(self, llm_service: LLMService):
        with patch.object(llm_service, "chat", new_callable=AsyncMock) as mock_chat:
            mock_chat.side_effect = Exception("API error")
            result = await llm_service.diagnose_fallback("some thermalmonitord log", None, [])
            assert result["category"] == "传感器/热管理"
            assert "传感器链路" in result["reasoning"]

    @pytest.mark.asyncio
    async def test_uses_generic_fallback_for_unknown_text(self, llm_service: LLMService):
        with patch.object(llm_service, "chat", new_callable=AsyncMock) as mock_chat:
            mock_chat.side_effect = Exception("timeout")
            result = await llm_service.diagnose_fallback("plain text", None, [])
            assert result["category"] == "无法判断"
            assert result["primary_suspect"] == "需要更多日志"

    def test_system_prompt_mentions_json_only(self):
        assert "只输出 JSON" in FALLBACK_SYSTEM_PROMPT


class TestGenerateReport:
    @pytest.mark.asyncio
    async def test_returns_report_string(self, llm_service: LLMService):
        with patch.object(llm_service, "chat", new_callable=AsyncMock) as mock_chat:
            mock_chat.return_value = "## 设备诊断摘要\n设备当前状态稳定"
            result = await llm_service.generate_report(
                {"device_model": "iPhone 15", "category": "传感器/热管理"},
                "free_triage_v2",
            )
            assert "# iPhone 重启日志初步分析报告" in result
            assert "## 初步结论" in result

            system_prompt = mock_chat.await_args.args[0]
            assert "免费初筛报告" in system_prompt
            assert "不要展开详细维修步骤" in system_prompt

    @pytest.mark.asyncio
    async def test_prompt_changes_for_technician_report(self, llm_service: LLMService):
        with patch.object(llm_service, "chat", new_callable=AsyncMock) as mock_chat:
            mock_chat.return_value = "技术诊断报告"
            await llm_service.generate_report(
                {"device_model": "iPhone 15", "category": "显示"},
                "technician_v2",
            )
            system_prompt = mock_chat.await_args.args[0]
            assert "维修师傅版报告" in system_prompt
            assert "检查点" in system_prompt

    @pytest.mark.asyncio
    async def test_returns_template_on_error(self, llm_service: LLMService):
        with patch.object(llm_service, "chat", new_callable=AsyncMock) as mock_chat:
            mock_chat.side_effect = Exception("timeout")
            template = "模板报告内容"
            result = await llm_service.generate_report(
                {"device_model": "iPhone 15"},
                "user_full_v2",
                template_report=template,
            )
            assert result == template

    def test_report_prompt_mentions_structure(self):
        assert "报告类型要求" in REPORT_SYSTEM_PROMPT


class TestBuildRulesSummary:
    def test_groups_by_category(self):
        rules = [
            {"category": "传感器/热管理", "rule_name": "thermalmonitord PRS0"},
            {"category": "传感器/热管理", "rule_name": "thermalmonitord mic1"},
            {"category": "NAND/存储", "rule_name": "ANS2 panic"},
        ]
        summary = build_rules_summary(rules)
        assert "传感器/热管理" in summary
        assert "NAND/存储" in summary

    def test_empty_rules(self):
        assert build_rules_summary([]) == ""


class TestSanitizeOutput:
    @pytest.mark.asyncio
    async def test_generate_report_strips_think_tags(self, llm_service: LLMService):
        with patch.object(llm_service, "chat", new_callable=AsyncMock) as mock_chat:
            mock_chat.return_value = "<think>internal reasoning</think>\nSummary recommendation"
            result = await llm_service.generate_report(
                {"device_model": "iPhone 15", "category": "display"},
                "free_triage_v2",
            )
            assert "<think>" not in result
            assert "Summary recommendation" in result or "初步结论" in result

    def test_sanitize_removes_think_and_code_fences(self, llm_service: LLMService):
        raw = "```text\n<think>hidden</think>\nVisible output\n```"
        assert llm_service._sanitize_llm_output(raw) == "Visible output"

    @pytest.mark.asyncio
    async def test_generate_free_report_normalizes_single_line_markdown(self, llm_service: LLMService):
        with patch.object(llm_service, "chat", new_callable=AsyncMock) as mock_chat:
            mock_chat.return_value = (
                "# iPhone 重启日志初步分析报告 **机型：** 暂无数据 **系统：** 暂无数据 "
                "## 初步结论 显示链路方向概率较高。 - 一级怀疑：屏幕总成 - 二级怀疑：屏幕排线/座子 "
                "## 下一步建议 1. 优先检查屏幕连接 2. 补充复现场景"
            )
            result = await llm_service.generate_report(
                {
                    "device_model": "未知",
                    "ios_version": "未知",
                    "log_type": "panic-full",
                    "category": "显示/触控/GPU",
                    "primary_suspect": "屏幕总成",
                    "secondary_suspect": "屏幕排线/座子",
                    "keywords": "DCP PANIC, MIPIDSI, iomfb",
                    "confidence_score": 100,
                    "confidence_label": "高",
                    "evidence_level": "A",
                },
                "free_triage_v2",
            )
            assert "# iPhone 重启日志初步分析报告" in result
            assert "\n## 初步结论\n" in result
            assert "\n## 下一步建议\n" in result
            assert "1. 优先检查屏幕连接" in result
