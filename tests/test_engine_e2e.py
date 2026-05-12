"""端到端测试：输入日志文本 → 验证输出分类和置信度范围。"""

import json
from pathlib import Path

import pytest

from engine.diagnosis_engine import DiagnosisEngine

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture
def engine():
    return DiagnosisEngine(data_dir=str(DATA_DIR) + "/")


class TestEngineE2E:
    """端到端诊断测试。"""

    @pytest.mark.asyncio
    async def test_thermalmonitord_prs0(self, engine):
        """thermalmonitord + PRS0 应输出传感器/热管理方向诊断。"""
        log_text = """Incident Identifier: E2E-001
Hardware Model: iPhone14,2
OS Version: iPhone OS 17.0 (21A329)
panicString: userspace watchdog timeout: thermalmonitord
Missing sensor(s): PRS0
service returned not alive
180 seconds since last successful checkin"""
        result = await engine.diagnose(log_text)

        # 日志类型
        assert result.parsed_log.log_type == "panic-full"

        # 关键词
        keywords = {kw.keyword for kw in result.keyword_hits}
        assert "thermalmonitord" in keywords
        assert "PRS0/Prs0" in keywords

        # 规则匹配
        assert len(result.matched_rules) > 0

        # 置信度
        assert 0 <= result.confidence.score <= 100
        assert result.confidence.label in ("高", "中", "低")
        assert result.confidence.evidence_level in ("A", "B", "C", "D")

        # 报告
        assert result.report.content
        assert result.report.report_id

    @pytest.mark.asyncio
    async def test_dcp_panic_display(self, engine):
        """DCP PANIC 应输出显示链路方向诊断。"""
        log_text = """Incident Identifier: E2E-002
Hardware Model: iPhone15,2
OS Version: iPhone OS 17.1
panicString: DCP PANIC: MIPIDSI
Timing out on commit
AppleDCPSynopsysMIPIDSIController"""
        result = await engine.diagnose(log_text)

        assert result.parsed_log.log_type == "panic-full"
        keywords = {kw.keyword for kw in result.keyword_hits}
        assert "DCP PANIC" in keywords or "MIPIDSI" in keywords
        assert result.confidence.score >= 0

    @pytest.mark.asyncio
    async def test_jetsam_event(self, engine):
        """JetsamEvent 应被识别为非硬件 panic。"""
        log_text = """JetsamEvent 2024-01-01
Hardware Model: iPhone12,1
OS Version: iPhone OS 16.5
memory status: under pressure
AppName: Safari
coalition: com.apple.webcontent"""
        result = await engine.diagnose(log_text)

        assert result.parsed_log.log_type == "JetsamEvent"
        # Jetsam 通常置信度较低
        assert result.confidence.score < 75

    @pytest.mark.asyncio
    async def test_baseband_panic(self, engine):
        """panic-base 应输出基带方向诊断。"""
        log_text = """panic-base 2024-01-01
Hardware Model: iPhone13,2
OS Version: iPhone OS 16.0
panicString: AppleBaseband: baseband crash
Kernel Version: Darwin Kernel 22.0"""
        result = await engine.diagnose(log_text)

        assert result.parsed_log.log_type == "panic-base"
        keywords = {kw.keyword for kw in result.keyword_hits}
        assert "AppleBaseband" in keywords or "panic-base" in keywords

    @pytest.mark.asyncio
    async def test_nand_ans_storage(self, engine):
        """ANS2/NAND 应输出存储方向诊断。"""
        log_text = """Incident Identifier: E2E-005
Hardware Model: iPhone14,2
OS Version: iPhone OS 17.0
panicString: ANS2: NAND_FindFlashMedia
Unexpected link down
NVMe error"""
        result = await engine.diagnose(log_text)

        assert result.parsed_log.log_type == "panic-full"
        keywords = {kw.keyword for kw in result.keyword_hits}
        assert "ANS2" in keywords or "NAND_FindFlashMedia" in keywords
        assert result.confidence.score >= 0

    @pytest.mark.asyncio
    async def test_empty_input_graceful(self, engine):
        """空输入应优雅处理，不崩溃。"""
        result = await engine.diagnose("")
        assert result.parsed_log.log_type == "unknown"
        assert result.confidence.score >= 0
        assert result.report.content

    @pytest.mark.asyncio
    async def test_custom_template(self, engine):
        """指定模板类型应生效。"""
        log_text = """Hardware Model: iPhone14,2
OS Version: iPhone OS 17.0
panicString: thermalmonitord Missing sensor(s): PRS0
watchdog timeout"""
        result = await engine.diagnose(log_text, template_type="technician_v2")
        assert result.report.template_type in ("technician_v2", "low_confidence_v2", "conflict_v2")
