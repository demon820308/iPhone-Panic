# QA Prompt: 数据工程验收

## 你的角色
你是 QA 工程师。你的任务是验收数据工程团队产出的 JSON 数据文件，确保数据完整、格式正确、内容无误。

## 验收对象
`data/` 目录下的 9 个 JSON 文件，由 `scripts/convert_excel_to_json.py` 从 `docs/` 中的 Excel 文件转换而来。

## 验收清单

### 一、基础检查（全部文件）

对 `data/` 下每个 JSON 文件执行：

1. **可解析性**：`json.load()` 不报错
2. **编码正确**：中文内容正常显示，不是乱码或 `\uXXXX` 转义
3. **无空文件**：每个文件 size > 0，且数组长度 > 0

写一个验证脚本 `tests/qa_data_validation.py` 自动执行以下所有检查。

### 二、逐文件验收

#### `data/rules_v2.json`
- [ ] 记录数 = **119** 条
- [ ] 每条记录包含 **34** 个字段（参照下方字段清单）
- [ ] `rule_id` 无重复，格式为 `V2-Rxxxx`
- [ ] `status` 值只有 `Active` 或 `Inactive`
- [ ] `priority` 值只有 `P0` / `P1` / `P2` / `P3`
- [ ] 优先级分布：P0=8, P1=43, P2=62, P3=6（合计119）
- [ ] `evidence_level` 值只有 `A` / `B` / `C` / `D`
- [ ] `keywords_all` / `keywords_any` / `keywords_optional` / `keywords_exclude` 均为数组类型（可以是空数组）
- [ ] `base_confidence` 为 float，范围 [0, 1]
- [ ] `base_score` 为 int
- [ ] 不存在意外的 `None` 字符串（应为 `null` 或空字符串）

必需字段清单：
```
rule_id, status, priority, evidence_level, device_scope, category,
log_type, trigger_scene, rule_name, keywords_all, keywords_any,
keywords_optional, keywords_exclude, user_impression, primary_suspect,
secondary_suspect, third_suspect, exclusion_reason, user_advice,
technician_advice, need_backup, can_flash, risk_level, base_confidence,
base_score, penalty, conflict_handling, auto_questions, source_note,
source_url, verified_by_repair, notes, version, date
```

#### `data/keyword_weights.json`
- [ ] 记录数 = **26** 条
- [ ] 每条包含：keyword, category, weight, description, ocr_variants, strength
- [ ] `keyword` 无重复
- [ ] `weight` 为 int，范围 [0, 100]
- [ ] `strength` 值只有 `强` 或 `弱`
- [ ] `ocr_variants` 为数组类型
- [ ] 抽查：`thermalmonitord` 的 weight=85，strength=强，ocr_variants 包含 `therrnalmonitord`
- [ ] 抽查：`JetsamEvent` 的 weight=35，strength=弱

#### `data/sensor_mapping.json`
- [ ] 记录数 ≥ **50** 条（合并去重后）
- [ ] 无完全重复的记录
- [ ] 抽查：`PRS0` 存在，confidence ≈ 0.88，evidence_level = A
- [ ] 抽查：`mic1` 存在，probable_component 包含"麦克风"或"尾插"相关描述

#### `data/conflict_rules.json`
- [ ] 记录数 = **8** 条
- [ ] `conflict_id` 从 C001 到 C008，无重复

#### `data/questionnaire.json`
- [ ] 记录数 = **10** 条
- [ ] `question_id` 从 Q001 到 Q010

#### `data/device_models.json`
- [ ] 记录数 = **9** 条
- [ ] 覆盖机型：iPhone 16 / 15 / 14 / 13 / 12 / 11 / XS-XR-SE / 8-X / 7及以下

#### `data/confidence_model.json`
- [ ] 记录数 = **10** 条

#### `data/report_templates.json`
- [ ] 与 `docs/iPhone_panic_report_templates_v2.json` 内容一致
- [ ] 包含 `templates` 和 `category_templates` 两个顶层 key
- [ ] `templates` 包含至少 6 个模板 key

#### `data/cases/` 目录
- [ ] 包含 5 个文件
- [ ] `iphone11_15.json` → **500** 条
- [ ] `iphone16_plus.json` → **100** 条
- [ ] `iphone_xs_xr_se.json` → **100** 条
- [ ] `iphone8_x.json` → **100** 条
- [ ] `iphone7_below.json` → **100** 条
- [ ] 总计 **900** 条（知识库120条单独存储或合并，确认总数）

### 三、数据一致性抽查

从 Excel 源文件中随机抽取 5 条规则，手动比对 JSON 中对应记录的每个字段是否一致。重点检查：
1. 分号分割的字段是否正确拆分为数组
2. 布尔字段是否正确转换（不是字符串 "是"/"否"）
3. 数值字段类型是否正确（float/int 不是 string）

### 四、转换脚本 Review

审查 `scripts/convert_excel_to_json.py`：
- [ ] 使用 Sheet 索引访问，不依赖中文 Sheet 名
- [ ] 分号分割逻辑正确处理空白项和 trim
- [ ] 布尔转换逻辑合理
- [ ] 异常处理：空行/缺失值不会导致崩溃

## 输出

生成验收报告，格式：
```
## 数据工程验收报告
日期：
验收人：

### 自动化检查结果
- qa_data_validation.py 输出: PASS / FAIL (附详情)

### 逐文件检查
- rules_v2.json: ✅/❌ (备注)
- keyword_weights.json: ✅/❌
- ...

### 数据一致性抽查
- 抽查规则1: V2-Rxxxx ✅/❌
- ...

### 代码 Review
- convert_excel_to_json.py: ✅/❌ (问题列表)

### 总结
PASS / FAIL，需修复项列表
```
