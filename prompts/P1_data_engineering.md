# Prompt: 数据工程 — Excel 转 JSON

## 你的角色
你是一个 Python 数据工程师。你的任务是将 `docs/` 目录下的 Excel 文件转化为结构化 JSON 文件，供后续诊断引擎直接加载。

## 项目背景
这是一个 iPhone panic log 智能诊断系统。系统核心知识存储在多个 Excel 文件中，包含诊断规则（119条）、关键词权值（27个）、Sensor对照表（60+条）、案例库（1020条）等。你需要把它们全部转为 JSON。

## 源文件清单

1. `docs/iPhone_panic_diagnosis_rules_v2.xlsx` — 主规则文件，包含以下 Sheet（按索引访问，因为中文 Sheet 名在代码中可能乱码）：
   - Sheet 0: 诊断规则表（119条，35列）
   - Sheet 1: 关键词权值表（27条，6列）
   - Sheet 2: Sensor对照表（10条，9列）
   - Sheet 3: 机型适配表（9条，5列）
   - Sheet 4: 冲突排除表（8条，6列）
   - Sheet 5: 问诊追问表（10条，5列）
   - Sheet 6: 置信模型（10条，3列）

2. `docs/iPhone_panic_cases_knowledge_base_120_v2.xlsx` — 120条通用案例 + Sensor对照表(32条)
3. `docs/iPhone11_15_panic_cases_500_v4.xlsx` — 500条案例 + Sensor对照表(28条)
4. `docs/iPhone16_plus_panic_cases_100_v3.xlsx` — 100条案例
5. `docs/iPhone_XS_XR_SE_panic_cases_100_v5.xlsx` — 100条案例 + Sensor对照表(8条)
6. `docs/iPhone8_X_panic_cases_100_v6.xlsx` — 100条案例 + Sensor对照表(10条)
7. `docs/iPhone7_and_below_panic_cases_100_v7.xlsx` — 100条案例
8. `docs/iPhone_panic_report_templates_v2.json` — 报告模板（已有JSON，直接复制）

## 输出要求

在项目根目录创建 `data/` 文件夹，生成以下文件：

### 1. `data/rules_v2.json` — 从 Sheet 0

每条规则的字段映射（Excel列索引 → JSON字段名）：

```
Col 0  → rule_id (string)
Col 1  → status (string: "Active"/"Inactive")
Col 2  → priority (string: "P0"/"P1"/"P2"/"P3")
Col 3  → evidence_level (string: "A"/"B"/"C"/"D")
Col 4  → device_scope (string)
Col 5  → category (string)
Col 6  → log_type (string)
Col 7  → trigger_scene (string)
Col 8  → rule_name (string)
Col 9  → keywords_all (string → 用分号";"分割为数组，trim每项)
Col 10 → keywords_any (同上，分号分割为数组)
Col 11 → keywords_optional (同上)
Col 12 → keywords_exclude (同上)
Col 13 → user_impression (string)
Col 14 → primary_suspect (string)
Col 15 → secondary_suspect (string)
Col 16 → third_suspect (string)
Col 17 → exclusion_reason (string)
Col 18 → user_advice (string)
Col 19 → technician_advice (string)
Col 20 → need_backup (string → 转布尔)
Col 21 → can_flash (string → 转布尔)
Col 22 → risk_level (string)
Col 23 → base_confidence (float)
Col 24 → base_score (int)
Col 25 → penalty (int)
Col 26 → conflict_handling (string)
Col 27 → auto_questions (string → 分号分割为数组)
Col 28 → source_note (string)
Col 29 → source_url (string)
Col 30 → verified_by_repair (string → 转布尔)
Col 31 → notes (string)
Col 32 → version (string)
Col 33 → date (string)
```

### 2. `data/keyword_weights.json` — 从 Sheet 1

```json
[
  {
    "keyword": "列0的值",
    "category": "列1",
    "weight": 列2(int),
    "description": "列3",
    "ocr_variants": ["列4用分号分割"],
    "strength": "列5"
  }
]
```

### 3. `data/sensor_mapping.json` — 合并多个来源

从以下位置收集 Sensor 数据并合并去重（以 sensor_key + device_scope 为联合去重键）：
- rules_v2.xlsx Sheet 2
- knowledge_base_120_v2.xlsx 的 Sensor Sheet
- iPhone11_15_500_v4.xlsx 的 Sensor Sheet
- iPhone_XS_XR_SE_100_v5.xlsx 的 Sensor Sheet
- iPhone8_X_100_v6.xlsx 的 Sensor Sheet

统一输出结构：
```json
{
  "sensor_key": "string",
  "device_scope": "string",
  "probable_component": "string",
  "secondary_suspect": "string",
  "typical_symptom": "string",
  "repair_sequence": "string",
  "confidence": float,
  "evidence_level": "string",
  "source": "来源文件名",
  "notes": "string"
}
```

### 4. `data/conflict_rules.json` — 从 Sheet 4 (8条)
### 5. `data/questionnaire.json` — 从 Sheet 5 (10条)
### 6. `data/device_models.json` — 从 Sheet 3 (9条)
### 7. `data/confidence_model.json` — 从 Sheet 6 (10条)

以上各表按列顺序提取，字段名用英文，参考列头含义命名。

### 8. `data/report_templates.json` — 直接复制
```
copy docs/iPhone_panic_report_templates_v2.json → data/report_templates.json
```

### 9. `data/cases/` — 5个案例文件

每个 xlsx 的主 Sheet（第一个 Sheet）转为 JSON 数组：
- `data/cases/iphone11_15.json` (500条)
- `data/cases/iphone16_plus.json` (100条)
- `data/cases/iphone_xs_xr_se.json` (100条)
- `data/cases/iphone8_x.json` (100条)
- `data/cases/iphone7_below.json` (100条)

字段名用英文，参考各文件列头含义命名。

## 技术要求

1. 使用 `openpyxl` 读取 Excel
2. 用 Sheet 索引（index）而非中文 Sheet 名访问，避免编码问题
3. 所有 JSON 输出 `ensure_ascii=False, indent=2`，UTF-8 编码
4. 写一个统一的转换脚本 `scripts/convert_excel_to_json.py`，一键运行生成所有文件
5. 分号分割字段转数组时，去掉空白项，trim 每个值
6. None/空值字段保留为 null 或空字符串
7. 运行完毕后打印统计：每个文件的记录数

## 验收标准

- `python scripts/convert_excel_to_json.py` 一键运行无报错
- `data/rules_v2.json` 有 119 条记录
- `data/keyword_weights.json` 有 27 条记录
- `data/sensor_mapping.json` 合并去重后 ≥ 50 条
- 所有 JSON 文件可被 `json.load()` 正常解析
- 中文内容正确显示（不是乱码）
