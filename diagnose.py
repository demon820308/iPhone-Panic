#!/usr/bin/env python3
"""iPhone Panic Log 智能诊断命令行入口。"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

# 确保项目根目录在 sys.path 中
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from engine.diagnosis_engine import DiagnosisEngine


class LocalizedArgumentParser(argparse.ArgumentParser):
    """为命令行帮助与参数错误提供中文输出。"""

    def format_help(self) -> str:
        help_text = super().format_help()
        replacements = {
            "usage: ": "用法：",
            "positional arguments:": "位置参数：",
            "options:": "可选参数：",
            "show this help message and exit": "显示此帮助信息并退出",
        }
        for source, target in replacements.items():
            help_text = help_text.replace(source, target)
        return help_text

    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        print(f"错误：{message}", file=sys.stderr)
        print("使用 --help 查看完整帮助。", file=sys.stderr)
        self.exit(2)


def main() -> None:
    parser = LocalizedArgumentParser(
        add_help=False,
        description="iPhone Panic Log 智能诊断引擎"
    )
    parser.add_argument(
        "-h", "--help",
        action="help",
        help="显示此帮助信息并退出",
    )
    parser.add_argument(
        "text",
        nargs="?",
        help="直接粘贴的日志文本",
    )
    parser.add_argument(
        "--file", "-f",
        type=str,
        help="日志文件路径",
    )
    parser.add_argument(
        "--template", "-t",
        type=str,
        default="free_triage_v2",
        help="报告模板类型（默认 free_triage_v2）",
    )
    parser.add_argument(
        "--data-dir",
        type=str,
        default="data/",
        help="数据文件目录（默认 data/）",
    )

    args = parser.parse_args()

    # 获取日志文本
    raw_text = ""
    if args.file:
        file_path = Path(args.file)
        if not file_path.exists():
            print(f"错误：文件不存在：{args.file}", file=sys.stderr)
            sys.exit(1)
        raw_text = file_path.read_text(encoding="utf-8")
    elif args.text:
        raw_text = args.text
    else:
        print("错误：请提供日志文本或 --file 参数", file=sys.stderr)
        parser.print_help()
        sys.exit(1)

    # 运行诊断
    engine = DiagnosisEngine(data_dir=args.data_dir)
    result = asyncio.run(engine.diagnose(raw_text, template_type=args.template))

    # 输出报告
    print(result.report.content)
    print()
    print(f"--- 置信度信息 ---")
    print(f"评分：{result.confidence.score}/100")
    print(f"等级：{result.confidence.label}")
    print(f"证据级别：{result.confidence.evidence_level}")
    print(f"命中关键词：{', '.join(kw.keyword for kw in result.keyword_hits) or '无'}")
    print(f"命中规则数：{len(result.matched_rules)}")


if __name__ == "__main__":
    main()
