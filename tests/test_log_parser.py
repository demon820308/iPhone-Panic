"""测试 log_parser 模块。"""

import pytest

from engine.log_parser import ParsedLog, parse_log


class TestLogParser:
    """测试四种日志类型识别。"""

    def test_panic_full(self):
        text = """Incident Identifier: ABC123
Hardware Model: iPhone14,2
OS Version: iPhone OS 16.0 (20A362)
panicString: userspace watchdog timeout: thermalmonitord
Missing sensor(s): PRS0"""
        result = parse_log(text)
        assert result.log_type == "panic-full"
        assert "iPhone14,2" in result.device_model

    def test_panic_base(self):
        text = """panic-base 2024-01-01
Hardware Model: iPhone13,2
OS Version: iPhone OS 15.0
AppleBaseband: baseband crash
Kernel Version: Darwin Kernel 21.0"""
        result = parse_log(text)
        assert result.log_type == "panic-base"
        assert "AppleBaseband" in result.raw_text

    def test_jetsam_event(self):
        text = """JetsamEvent 2024-01-01
Hardware Model: iPhone12,1
OS Version: iPhone OS 16.5
memory status: under pressure
AppName: Safari
coalition: com.apple.webcontent"""
        result = parse_log(text)
        assert result.log_type == "JetsamEvent"

    def test_unknown(self):
        text = """Some random log text
without any recognizable patterns
Just plain text"""
        result = parse_log(text)
        assert result.log_type == "unknown"

    def test_device_model_extraction(self):
        text = """Product: iPhone15,2
OS Version: 17.0
panicString: test panic"""
        result = parse_log(text)
        assert result.device_model == "iPhone15,2"

    def test_ios_version_extraction(self):
        text = """OS Version: iPhone OS 17.1.1 (21B101)
panicString: test"""
        result = parse_log(text)
        assert "17.1.1" in result.ios_version

    def test_ios_version_extraction_stops_at_escaped_newline(self):
        text = r"""OS version: 22H340\nKernel version: Darwin Kernel Version 24.6.0
panicString: test"""
        result = parse_log(text)
        assert result.ios_version == "22H340"

    def test_kernel_version_extraction(self):
        text = """Kernel Version: Darwin Kernel 23.1.0
panicString: test"""
        result = parse_log(text)
        assert "23.1.0" in result.kernel_version

    def test_panic_string_extraction(self):
        text = """panicString: userspace watchdog timeout: thermalmonitord
Missing sensor(s): PRS0

Extra context here"""
        result = parse_log(text)
        assert "thermalmonitord" in result.panic_string
        assert "PRS0" in result.panic_string

    def test_panic_full_with_panic_string_keyword(self):
        """有 panicString 但无 panic-full 标识时仍归类为 panic-full。"""
        text = """Hardware Model: iPhone14,2
panicString: some panic content here"""
        result = parse_log(text)
        assert result.log_type == "panic-full"

    def test_empty_text(self):
        result = parse_log("")
        assert result.log_type == "unknown"
        assert result.device_model == ""
