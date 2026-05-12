# 最终打包清单

日期：2026-05-09  
工作目录：`E:\iPhone Panic`  
整理依据：仅基于仓库中已落盘的 QA 报告、实现代码、测试文件和既有验证结果整理，不补写未验证信息。

## 1. 交付范围说明

本清单用于最终交付前逐项核对，覆盖 QA1、QA2、QA3、QA4 的正式报告与核心实现产物。  
其中，“必须带走”表示构成当前阶段交付闭环的核心材料；“可选补充”表示有助于复核、留档或后续扩展，但不影响当前阶段主交付闭环。

## 2. 必须带走

### 2.1 QA 正式报告

| 级别 | 路径 | 用途说明 |
| --- | --- | --- |
| 必须 | `reports/qa1_data_review_report.md` | QA1 数据工程验证正式报告，记录数据文件检查、一致性抽检和修复结果。 |
| 必须 | `reports/qa1_delivery_summary.md` | QA1 交付总结，补充数据侧最终结论与可追溯核对点。 |
| 必须 | `reports/qa2_engine_review_report.md` | QA2 诊断引擎验证正式报告，记录引擎代码审查、边界测试、Gold Test 与性能结果。 |
| 必须 | `reports/qa3_api_review_report.md` | QA3 API 后端验证正式报告，记录 FastAPI 启动、接口、持久化、错误处理与配置核对。 |
| 必须 | `reports/qa4_frontend_review_report.md` | QA4 前端验证正式报告，记录页面路由、交互流、构建与响应式检查结果。 |
| 必须 | `reports/qa_overall_summary.md` | QA1 / QA2 / QA3 / QA4 / QA5 / QA6 / QA7 阶段总汇总，适合作为交付时的总览材料。 |

### 2.2 QA1 数据与规则产物

| 级别 | 路径 | 用途说明 |
| --- | --- | --- |
| 必须 | `data/rules_v2.json` | 规则主配置，QA1 的核心数据文件之一。 |
| 必须 | `data/keyword_weights.json` | 关键字权重配置，QA1 数据校验与引擎匹配的重要输入。 |
| 必须 | `data/sensor_mapping.json` | 传感器映射配置，QA1 与 QA2 中均有验证覆盖。 |
| 必须 | `data/conflict_rules.json` | 冲突规则配置，用于诊断规则冲突处理。 |
| 必须 | `data/questionnaire.json` | 问卷配置，用于前后端问诊流程。 |
| 必须 | `data/device_models.json` | 设备型号配置，用于机型分流与规则适配。 |
| 必须 | `data/confidence_model.json` | 置信度模型配置，用于评分与输出等级。 |
| 必须 | `data/report_templates.json` | 报告模板配置，用于结果与技术报告生成。 |
| 必须 | `data/cases/` | QA1 数据案例集目录，包含已验证的案例 JSON 文件。 |
| 必须 | `scripts/convert_excel_to_json.py` | Excel 转 JSON 的转换脚本，是 QA1 数据落盘链路中的关键实现。 |
| 必须 | `tests/qa_data_validation.py` | QA1 自动化校验脚本，可复核数据一致性与结构有效性。 |

### 2.3 QA2 诊断引擎产物

| 级别 | 路径 | 用途说明 |
| --- | --- | --- |
| 必须 | `engine/data_loader.py` | 数据加载与归一化入口。 |
| 必须 | `engine/log_parser.py` | 日志类型解析与分流逻辑。 |
| 必须 | `engine/keyword_extractor.py` | 关键字提取逻辑，支持文本与 OCR 变体输入。 |
| 必须 | `engine/rule_matcher.py` | 规则匹配逻辑。 |
| 必须 | `engine/conflict_resolver.py` | 规则冲突消解逻辑。 |
| 必须 | `engine/confidence_calculator.py` | 置信度计算逻辑。 |
| 必须 | `engine/report_generator.py` | 报告生成逻辑。 |
| 必须 | `engine/diagnosis_engine.py` | 引擎编排与主流程。 |
| 必须 | `engine/__init__.py` | 引擎包初始化文件。 |
| 必须 | `diagnose.py` | 命令行诊断入口，用于本地复核与最小运行验证。 |
| 必须 | `tests/conftest.py` | QA2 测试收集与环境准备。 |
| 必须 | `tests/test_confidence.py` | 置信度相关测试。 |
| 必须 | `tests/test_conflict_resolver.py` | 冲突消解测试。 |
| 必须 | `tests/test_engine_boundaries.py` | 引擎边界测试。 |
| 必须 | `tests/test_engine_e2e.py` | 引擎端到端测试。 |
| 必须 | `tests/test_keyword_extractor.py` | 关键字提取测试。 |
| 必须 | `tests/test_log_parser.py` | 日志解析测试。 |
| 必须 | `tests/test_rule_matcher.py` | 规则匹配测试。 |
| 必须 | `tests/gold_test_set.json` | QA2 Gold Test 数据集，作为高置信度回归样本。 |

### 2.4 QA3 API 后端产物

| 级别 | 路径 | 用途说明 |
| --- | --- | --- |
| 必须 | `server/main.py` | FastAPI 应用入口。 |
| 必须 | `server/config.py` | 后端配置与环境变量读取。 |
| 必须 | `server/database.py` | SQLite 连接与持久化层。 |
| 必须 | `server/helpers.py` | 后端辅助函数。 |
| 必须 | `server/models.py` | 数据模型定义。 |
| 必须 | `server/routes/diagnose.py` | 诊断相关 API 路由。 |
| 必须 | `server/routes/report.py` | 报告相关 API 路由。 |
| 必须 | `server/routes/history.py` | 历史记录相关 API 路由。 |
| 必须 | `server/routes/__init__.py` | 路由包初始化文件。 |
| 必须 | `server/services/ocr_service.py` | OCR 服务实现，当前直连 PaddleOCR。 |
| 必须 | `server/services/__init__.py` | 服务包初始化文件。 |
| 必须 | `server/__init__.py` | 后端包初始化文件。 |
| 必须 | `tests/test_api_backend.py` | QA3 后端验证测试。 |

### 2.5 QA4 前端产物

| 级别 | 路径 | 用途说明 |
| --- | --- | --- |
| 必须 | `frontend/src/App.jsx` | 前端主应用入口与页面编排。 |
| 必须 | `frontend/src/api.js` | 前端 API 调用封装。 |
| 必须 | `frontend/src/main.jsx` | React 挂载入口。 |
| 必须 | `frontend/src/storage.js` | 本地存储与状态持久化辅助。 |
| 必须 | `frontend/src/styles.css` | 前端样式与响应式布局。 |
| 必须 | `frontend/index.html` | 前端页面 HTML 入口。 |
| 必须 | `frontend/package.json` | 前端依赖与脚本定义。 |
| 必须 | `frontend/package-lock.json` | 前端依赖锁定文件。 |

### 2.6 运行与验证闭环

| 级别 | 路径 | 用途说明 |
| --- | --- | --- |
| 必须 | `tests/` | 测试目录整体保留，用于复核 QA1、QA2、QA3 的自动化验证。 |
| 必须 | `reports/` | 报告目录整体保留，用于最终交付时追溯各阶段验证结果。 |

## 3. 可选补充

以下内容不影响当前阶段主交付闭环，但可作为留档、演示或后续扩展的补充材料：

| 级别 | 路径 | 用途说明 |
| --- | --- | --- |
| 可选 | `docs/` | 原始 Excel、JSON、MD、DOCX 及项目文档包等来源材料，适合留档与二次核对。 |
| 可选 | `docs/iPhone_panic_diagnosis_rules_v2.xlsx` | 规则来源表的原始编辑稿。 |
| 可选 | `docs/iPhone_panic_report_templates_v2.docx` | 报告模板的可编辑原稿。 |
| 可选 | `docs/iPhone_panic_report_templates_v2.json` | 报告模板对应的数据版本。 |
| 可选 | `docs/iPhone_panic_report_templates_v2.md` | 报告模板对应的 Markdown 版本。 |
| 可选 | `docs/iPhone11_15_panic_cases_500_v4.xlsx` 等机型案例 Excel | QA1 原始案例来源材料，适合留档但不属于运行必需品。 |
| 可选 | `docs/iPhone_Panic_诊断小程序_项目文档包_v1.zip` | 既有项目文档包，适合作为归档附件。 |
| 可选 | `frontend/dist/` | 前端构建产物，适合直接演示或离线核对页面效果。 |
| 可选 | `server/app.db` | 当前仓库中的 SQLite 现有验证痕迹，可作为交付前核对样本。 |
| 可选 | `tests/tmp_api_backend.db` | QA3 相关临时验证数据库。 |
| 可选 | `tests/tmp_api_backend_history_debug.db` | QA3 历史接口调试数据库。 |
| 可选 | `tests/tmp_api_backend_qa3.db` | QA3 独立验证数据库。 |

## 4. 不建议纳入正式交付包

以下内容属于本地构建或解释器缓存，不建议作为正式交付包的一部分：

| 类型 | 示例路径 | 说明 |
| --- | --- | --- |
| 不建议 | `frontend/node_modules/` | 前端依赖安装目录，体积大且可由 `package.json` / `package-lock.json` 重建。 |
| 不建议 | `engine/__pycache__/` | Python 字节码缓存。 |
| 不建议 | `server/__pycache__/` | Python 字节码缓存。 |
| 不建议 | `server/routes/__pycache__/` | Python 字节码缓存。 |
| 不建议 | `server/services/__pycache__/` | Python 字节码缓存。 |
| 不建议 | `tests/__pycache__/` | Python 字节码缓存。 |
| 不建议 | `frontend/node_modules/.vite/` | Vite 本地缓存与中间产物。 |
| 不建议 | `frontend/node_modules/.package-lock.json` | 依赖安装过程中的内部锁文件，不是项目交付主文件。 |
| 不建议 | `*.pyc` | 运行时缓存字节码。 |

## 5. 推荐归档目录结构

建议将正式交付包整理为以下结构，便于对方逐层核对：

```text
final_delivery_package/
├─ reports/
│  ├─ qa1_data_review_report.md
│  ├─ qa1_delivery_summary.md
│  ├─ qa2_engine_review_report.md
│  ├─ qa3_api_review_report.md
│  ├─ qa4_frontend_review_report.md
│  ├─ qa_overall_summary.md
│  └─ final_delivery_package_manifest.md
├─ data/
│  ├─ rules_v2.json
│  ├─ keyword_weights.json
│  ├─ sensor_mapping.json
│  ├─ conflict_rules.json
│  ├─ questionnaire.json
│  ├─ device_models.json
│  ├─ confidence_model.json
│  ├─ report_templates.json
│  └─ cases/
├─ engine/
├─ server/
├─ frontend/
│  ├─ src/
│  ├─ index.html
│  ├─ package.json
│  └─ package-lock.json
├─ scripts/
│  └─ convert_excel_to_json.py
├─ tests/
│  ├─ qa_data_validation.py
│  ├─ test_api_backend.py
│  ├─ gold_test_set.json
│  └─ other QA2 test files...
├─ diagnose.py
└─ optional_refs/
   ├─ docs/
   ├─ frontend/dist/
   └─ evidence_db/
```

说明：
- `optional_refs/` 仅作为示意目录，实际是否纳入可按交付范围裁剪。
- 若对方需要源始材料追溯，可将 `docs/` 直接并入正式包；若以最小交付为目标，则保留为单独补充包更合适。

## 6. 最终核对项

交付前建议按以下项目逐项勾核：

- QA1、QA2、QA3、QA4、QA5、QA6、QA7 正式报告已全部纳入。
- `reports/qa_overall_summary.md` 已纳入，并能对应四个阶段的最终 PASS 结论。
- QA1 的核心数据文件、案例目录与转换脚本已纳入。
- QA2 的引擎源码、测试文件与 `gold_test_set.json` 已纳入。
- QA3 的后端入口、路由、服务、配置、模型与 API 测试已纳入。
- QA4 的前端源码、HTML 入口与依赖清单已纳入。
- `diagnose.py` 已纳入，且可作为本地复核入口。
- `frontend/package.json` 与 `frontend/package-lock.json` 已纳入，便于重建前端环境。
- 已明确排除 `frontend/node_modules/`、`__pycache__/`、`*.pyc` 等缓存或重建型目录。
- 若采用扩展包，已将 `docs/`、`frontend/dist/` 与临时数据库按“可选补充”方式单独标注，不与核心交付物混淆。

## 7. 已知不一致或风险提示

- QA3 当前历史接口行为依赖 `X-User-Token` 或 `user_token`，比早期“匿名历史访问”的理解更严格；若对外交付文案仍沿用旧说法，建议同步更新说明。
- QA4 报告里已指出 `frontend/src/App.jsx` 仍然偏大，功能已通过验证，但后续维护存在拆分收益空间。
- `server/app.db` 与 `tests/tmp_*.db` 只能视为验证痕迹，不建议作为唯一正式数据源。
- 仓库中未见独立后端依赖清单文件；当前交付更依赖源码与前端 `package.json` / `package-lock.json` 的可重建性。

