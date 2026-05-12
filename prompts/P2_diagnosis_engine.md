# Prompt: 诊断引擎开发

## 你的角色
你是一个 Python 后端/算法工程师。你的任务是实现 iPhone panic log 智能诊断引擎，使其可以通过命令行独立运行。

## 项目背景
这是一个 iPhone panic log 智能诊断系统。用户上传/粘贴 panic 日志文本，系统自动识别日志类型、提取关键词、匹配规则、计算置信度、生成诊断报告。

## 前置依赖
`data/` 目录下已有以下 JSON 数据文件（由数据工程任务生成）：
- `data/rules_v2.json` — 119 条诊断规则
- `data/keyword_weights.json` — 27 个关键词及权重
- `data/sensor_mapping.json` — 60+ 条 Sensor 对照
- `data/conflict_rules.json` — 8 条冲突排除规则
- `data/questionnaire.json` — 10 条问诊追问
- `data/device_models.json` — 9 个机型系列
- `data/confidence_model.json` — 置信度计算模型
- `data/report_templates.json` — 报告模板

## 要求实现的模块

在 `engine/` 目录下创建以下 8 个 Python 文件。Python 3.10+，不依赖任何第三方库（仅标准库），测试用 pytest。

### Module 1: `engine/data_loader.py`

加载并缓存 `data/` 目录下所有 JSON 文件。

```python
class DataLoader:
    def __init__(self, data_dir: str = "data/")
    def get_rules(self) -> list[dict]
    def get_keywords(self) -> list[dict]
    def get_sensors(self) -> list[dict]
    def get_conflicts(self) -> list[dict]
    def get_questions(self) -> list[dict]
    def get_device_models(self) -> list[dict]
    def get_confidence_model(self) -> list[dict]
    def get_templates(self) -> dict
```

### Module 2: `engine/log_parser.py`

识别日志类型，提取结构化字段。

```python
@dataclass
class ParsedLog:
    log_type: str          # "panic-full" | "panic-base" | "JetsamEvent" | "unknown"
    device_model: str      # e.g. "iPhone14,2"
    ios_version: str
    kernel_version: str
    panic_string: str      # panicString 段落
    raw_text: str

def parse_log(raw_text: str) -> ParsedLog
```

识别逻辑：
- 包含 `panicString` 且有 panic-full 特征 → `panic-full`
- 包含 `panic-base` 或 `AppleBaseband` → `panic-base`
- 包含 `JetsamEvent` 且不含 panicString → `JetsamEvent`
- 否则 → `unknown`

设备/版本提取：正则匹配 `Product:`, `OS Version:`, `Kernel Version:` 等。

### Module 3: `engine/keyword_extractor.py`

扫描文本中 27 个关键词及其 OCR 变体。

```python
@dataclass
class KeywordHit:
    keyword: str        # 标准名
    matched_text: str   # 实际匹配文本
    weight: int
    strength: str       # "强" | "弱"
    category: str

def extract_keywords(text: str, keyword_table: list[dict]) -> list[KeywordHit]
```

- 大小写不敏感匹配
- 同时匹配标准名和 `ocr_variants` 中的变体
- 同一关键词只记一次

### Module 4: `engine/rule_matcher.py`

遍历 119 条规则，返回所有匹配的规则。

```python
@dataclass
class RuleMatch:
    rule: dict
    all_keywords_hit: list[str]
    any_keywords_hit: list[str]
    optional_keywords_hit: list[str]
    exclude_keywords_hit: list[str]

def match_rules(extracted_keywords: list[KeywordHit], parsed_log: ParsedLog, rules: list[dict]) -> list[RuleMatch]
```

匹配算法（对每条规则）：
1. status != "Active" → 跳过
2. keywords_exclude 中任一命中 → 跳过（此规则不匹配）
3. keywords_all 非空，且未全部命中 → 跳过
4. keywords_any 非空，且一个都没命中 → 跳过
5. 以上全通过 → 命中，记录 optional 命中情况

返回结果按 priority 排序：P0 > P1 > P2 > P3。

### Module 5: `engine/conflict_resolver.py`

多规则命中时的冲突仲裁。

```python
@dataclass
class ResolvedResult:
    primary_rule: RuleMatch
    secondary_rules: list[RuleMatch]
    dropped_rules: list[RuleMatch]
    conflict_notes: list[str]
    confidence_penalty: int

def resolve_conflicts(matches: list[RuleMatch], conflict_table: list[dict]) -> ResolvedResult
```

8 条核心冲突规则：
- C001: ANS/NAND + watchdog 同时命中 → ANS/NAND 优先，watchdog 降权
- C002: DCP PANIC + 换屏维修史 → 显示链路优先
- C003: thermalmonitord + DCP PANIC → 独立打分取高者
- C004: panic-base + Wi-Fi/PCIe → 基带优先确认
- C005: JetsamEvent + 任何硬件强关键词 → 硬件优先，Jetsam 降为参考
- C006: 未知 sensor array 值 → 整体降权
- C007: 恢复错误 4013/4014 + 无其他线索 → 数据风险优先
- C008: 用户只上传一张截图 → 整体降权

如果只有一条规则命中，直接作为 primary_rule，无冲突。

### Module 6: `engine/confidence_calculator.py`

```python
@dataclass
class ConfidenceResult:
    score: int           # 0-100
    label: str           # "高" | "中" | "低"
    evidence_level: str  # "A" | "B" | "C" | "D"
    breakdown: dict      # 各项加分/扣分明细

def calculate_confidence(resolved: ResolvedResult, keyword_hits: list[KeywordHit], parsed_log: ParsedLog, questionnaire_answers: dict | None, confidence_model: list[dict]) -> ConfidenceResult
```

计算公式：
```
score = base_score + keyword_bonus + consistency_bonus + questionnaire_bonus - ocr_penalty - conflict_penalty

base_score: P0→50, P1→40, P2→30, P3→20
keyword_bonus: 命中的强关键词权重求和后缩放到 +5~50 范围；ALL全中额外+20；每个OPTIONAL命中+5
ocr_penalty: -10~25（本阶段先固定为0，后续OCR接入后调整）
conflict_penalty: 来自 conflict_resolver 的 confidence_penalty
questionnaire_bonus: 问诊答案吻合 +5~20（无问诊答案时为0）

score ≥ 75 → label="高"
50 ≤ score < 75 → label="中"
score < 50 → label="低"

score ≥ 80 且有强关键词 → evidence_level="A"
60 ≤ score < 80 → "B"
40 ≤ score < 60 → "C"
score < 40 → "D"
```

score 最终 clamp 到 [0, 100]。

### Module 7: `engine/report_generator.py`

```python
@dataclass
class DiagnosisReport:
    report_id: str
    template_type: str
    content: str
    variables: dict

def generate_report(template_type: str, resolved: ResolvedResult, confidence: ConfidenceResult, parsed_log: ParsedLog, keyword_hits: list[KeywordHit], templates: dict) -> DiagnosisReport
```

- report_id: 用 uuid4 生成
- 模板选择：默认 `free_triage_v2`；低置信度用 `low_confidence_v2`；有冲突用 `conflict_v2`
- 变量填充：`str.replace("{variable_name}", value)` 替换模板中的占位符
- 所有未能填充的变量替换为 "暂无数据"

### Module 8: `engine/diagnosis_engine.py`（入口）

```python
@dataclass
class DiagnosisResult:
    parsed_log: ParsedLog
    keyword_hits: list[KeywordHit]
    matched_rules: list[RuleMatch]
    resolved: ResolvedResult
    confidence: ConfidenceResult
    report: DiagnosisReport

class DiagnosisEngine:
    def __init__(self, data_dir: str = "data/")
    def diagnose(self, raw_text: str, template_type: str = "free_triage_v2", questionnaire: dict = None) -> DiagnosisResult
```

串联流程：parse_log → extract_keywords → match_rules → resolve_conflicts → calculate_confidence → generate_report

### 命令行入口 `diagnose.py`（放项目根目录）

```bash
python diagnose.py "粘贴的日志文本"
python diagnose.py --file path/to/log.ips
python diagnose.py --template technician_v2 "日志文本"
```

输出：打印诊断报告文本 + 置信度信息。

## 测试要求

在 `tests/` 目录下创建测试文件，使用 pytest：

1. `test_log_parser.py` — 测试 panic-full/panic-base/JetsamEvent/unknown 四种识别
2. `test_keyword_extractor.py` — 测试 27 个关键词标准名和 OCR 变体能否正确识别
3. `test_rule_matcher.py` — 至少 10 条规则的正例和反例
4. `test_conflict_resolver.py` — 测试 C001/C005/C008 三个关键冲突场景
5. `test_confidence.py` — 测试高/中/低 各至少 2 个用例
6. `test_engine_e2e.py` — 3-5 个完整的端到端用例（输入日志文本→验证输出分类和置信度范围）

## 目录结构

```
engine/
├── __init__.py
├── data_loader.py
├── log_parser.py
├── keyword_extractor.py
├── rule_matcher.py
├── conflict_resolver.py
├── confidence_calculator.py
├── report_generator.py
└── diagnosis_engine.py
diagnose.py
tests/
├── test_log_parser.py
├── test_keyword_extractor.py
├── test_rule_matcher.py
├── test_conflict_resolver.py
├── test_confidence.py
└── test_engine_e2e.py
```

## 验收标准

1. `python diagnose.py "包含 thermalmonitord Missing sensor PRS0 的日志"` 能正确输出传感器/热管理方向的诊断报告
2. `pytest tests/ -v` 全部通过
3. 引擎不依赖任何第三方库（仅标准库 + pytest 测试）
