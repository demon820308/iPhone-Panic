# QA Prompt: 诊断引擎验收

## 你的角色
你是 QA 工程师 + Code Reviewer。你的任务是验收诊断引擎的代码质量和功能正确性。

## 验收对象
- `engine/` 目录下 8 个 Python 模块
- `diagnose.py` 命令行入口
- `tests/` 目录下的单元测试

## 一、代码 Review 清单

### 架构审查
- [ ] 8 个模块职责单一，不存在循环依赖
- [ ] `diagnosis_engine.py` 只做串联编排，不包含业务逻辑
- [ ] 所有模块不依赖第三方库（仅标准库）
- [ ] dataclass 定义合理，字段命名清晰

### 逐模块 Review

#### `data_loader.py`
- [ ] 加载路径可配置，不硬编码
- [ ] JSON 解析错误有明确异常提示（哪个文件出错）
- [ ] 数据加载后有缓存，不重复读取文件

#### `log_parser.py`
- [ ] 日志类型识别逻辑覆盖 4 种类型：panic-full / panic-base / JetsamEvent / unknown
- [ ] 正则表达式提取 device_model / ios_version / kernel_version 是否健壮
- [ ] panicString 提取逻辑能处理不同格式的日志
- [ ] 空输入/乱码输入不崩溃，返回 unknown 类型

#### `keyword_extractor.py`
- [ ] 大小写不敏感匹配
- [ ] OCR 变体匹配正确（如 `therrnalmonitord` 能匹配到 `thermalmonitord`）
- [ ] 同一关键词只返回一次（去重）
- [ ] 空文本输入返回空列表，不崩溃

#### `rule_matcher.py`
- [ ] 跳过 status != "Active" 的规则
- [ ] EXCLUDE 优先判断（命中任一即排除）
- [ ] ALL 关键词必须全中
- [ ] ANY 关键词至少中一个
- [ ] OPTIONAL 只影响置信度，不影响是否命中
- [ ] 空关键词列表（`[]`）的规则正确处理（ALL为空=无条件，ANY为空=不检查）
- [ ] 返回结果按 P0>P1>P2>P3 排序

#### `conflict_resolver.py`
- [ ] 单规则命中时无冲突处理，直接返回
- [ ] 多规则命中时正确应用 8 条冲突规则
- [ ] 降权分值在合理范围
- [ ] conflict_notes 有可读的中文说明

#### `confidence_calculator.py`
- [ ] 公式实现与规格文档一致
- [ ] score 最终 clamp 到 [0, 100]
- [ ] label 分级正确：≥75 高，50-74 中，<50 低
- [ ] evidence_level 分级正确
- [ ] breakdown 字典记录了每项加分/扣分

#### `report_generator.py`
- [ ] 模板选择逻辑正确（低置信度→low_confidence 模板）
- [ ] 所有 `{variable}` 占位符被替换，无残留
- [ ] 未填充的变量替换为合理默认值，不是空白
- [ ] report_id 使用 UUID，无重复

#### `diagnosis_engine.py`
- [ ] 6 步流水线顺序正确
- [ ] 异常处理：某步骤失败不会导致整个引擎崩溃
- [ ] questionnaire 参数可选，为 None 时正常工作

### `diagnose.py` 命令行入口
- [ ] 支持直接传文本参数
- [ ] 支持 `--file` 参数读取文件
- [ ] 支持 `--template` 参数切换模板
- [ ] 输出格式可读

## 二、功能测试

### 2.1 运行已有测试
```bash
pytest tests/ -v --tb=short
```
- [ ] 所有测试通过
- [ ] 无 skip / xfail

### 2.2 补充边界测试

你需要手动补充以下边界情况测试，如果开发团队未覆盖：

| 测试场景 | 输入 | 预期 |
|---------|------|------|
| 空输入 | `""` | 不崩溃，返回 unknown 类型，低置信度 |
| 纯英文垃圾文本 | `"hello world random text"` | 不崩溃，无规则命中，低置信度 |
| 纯中文描述 | `"手机每3分钟重启一次"` | 不崩溃，无规则命中（因为没有 panic 关键词） |
| JetsamEvent 日志 | 包含 JetsamEvent 但不含 panicString | log_type=JetsamEvent，命中 R0001 |
| 典型 thermalmonitord | 包含 thermalmonitord + Missing sensor + PRS0 | 传感器/热管理方向，高置信度 |
| 典型 DCP | 包含 DCP PANIC + MIPIDSI | 显示链路方向 |
| 典型 ANS/NAND | 包含 ANS2 + Unexpected link down | 存储方向，高风险 |
| 冲突场景 | 同时包含 ANS2 + watchdog timeout | ANS 优先，watchdog 降权 |
| OCR 变体 | 输入 `therrnalmonitord` `rnissing sensor` | 正确识别为标准关键词 |
| 超长输入 | 10000+ 字符的日志 | 不超时，正常返回 |

### 2.3 Gold Test Set 验证

```bash
python -c "
import json
from engine.diagnosis_engine import DiagnosisEngine

engine = DiagnosisEngine()
with open('tests/gold_test_set.json') as f:
    tests = json.load(f)

passed = 0
failed = 0
for t in tests:
    result = engine.diagnose(t['input_text'])
    category_ok = t['expected_category'] in (result.resolved.primary_rule.rule.get('category','') if result.resolved.primary_rule else '')
    confidence_ok = t['expected_confidence_min'] <= result.confidence.score <= t['expected_confidence_max']
    if category_ok and confidence_ok:
        passed += 1
    else:
        failed += 1
        print(f'FAIL {t[\"test_id\"]}: expected={t[\"expected_category\"]}, got={result.resolved.primary_rule.rule.get(\"category\") if result.resolved.primary_rule else \"None\"}')

print(f'Result: {passed}/{len(tests)} passed ({passed/len(tests)*100:.1f}%)')
"
```

- [ ] 通过率 ≥ **85%**
- [ ] 所有 FAIL 用例有合理解释（记录到报告）

## 三、性能检查

- [ ] 单次诊断耗时 < **500ms**（在普通笔记本上）
- [ ] 引擎初始化（加载数据）耗时 < **2s**
- [ ] 内存占用合理（无明显内存泄漏）

## 输出

```
## 诊断引擎验收报告
日期：
验收人：

### Code Review
- data_loader.py: ✅/❌
- log_parser.py: ✅/❌
- keyword_extractor.py: ✅/❌
- rule_matcher.py: ✅/❌
- conflict_resolver.py: ✅/❌
- confidence_calculator.py: ✅/❌
- report_generator.py: ✅/❌
- diagnosis_engine.py: ✅/❌
代码问题列表：(如有)

### 功能测试
- 已有测试: X/Y passed
- 边界测试: X/10 passed
- Gold Test: XX/80 passed (XX%)

### 性能
- 单次诊断: XXms
- 初始化: XXms

### 总结
PASS / FAIL，需修复项列表
```
