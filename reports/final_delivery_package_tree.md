# 最终交付包目录树

日期：2026-05-09  
工作目录：`E:\iPhone Panic`  
整理依据：仅基于仓库中已落地的 QA 报告、实现代码、测试文件、源材料目录与既有验证结果整理，不补写未验证信息。

## 1. 顶层目录建议

以下为建议纳入最终交付包的顶层目录与文件。为方便对方直接拷贝归档，建议将“核心交付物”和“可选补充材料”分层放置，避免把缓存、临时数据库或构建产物混入主包。

| 级别 | 路径 | 建议 |
| --- | --- | --- |
| 必须 | `reports/` | 放置 QA 报告、总汇、交付清单与本文档，属于交付说明核心层。 |
| 必须 | `data/` | 放置 QA1 对应的数据配置与案例目录。 |
| 必须 | `engine/` | 放置 QA2 诊断引擎源码。 |
| 必须 | `server/` | 放置 QA3 后端源码。 |
| 必须 | `frontend/` | 放置 QA4 前端源码与依赖清单。 |
| 必须 | `scripts/` | 放置数据转换脚本。 |
| 必须 | `tests/` | 放置自动化测试与回归样本。 |
| 必须 | `diagnose.py` | 本地诊断入口文件。 |
| 可选 | `docs/` | 原始 Excel、DOCX、JSON、ZIP 等源材料，适合作为归档追溯附件。 |
| 可选 | `frontend/dist/` | 前端构建产物，适合作为离线演示或静态结果核对材料。 |
| 可选 | `server/app.db` | 当前仓库中的 SQLite 验证痕迹，可用于交付前核对。 |
| 可选 | `tests/tmp_*.db` | QA3 相关临时验证数据库，仅作核对痕迹保留。 |

## 2. 各目录核心文件

### 2.1 `reports/`

该目录建议保留全部正式报告与交付说明文件，作为最终交付的总入口。

必须带走：

| 路径 | 说明 |
| --- | --- |
| `reports/qa1_data_review_report.md` | QA1 数据工程验证正式报告。 |
| `reports/qa1_delivery_summary.md` | QA1 交付总结。 |
| `reports/qa2_engine_review_report.md` | QA2 诊断引擎验证正式报告。 |
| `reports/qa3_api_review_report.md` | QA3 API 后端验证正式报告。 |
| `reports/qa4_frontend_review_report.md` | QA4 前端验证正式报告。 |
| `reports/qa_overall_summary.md` | QA1 / QA2 / QA3 / QA4 / QA5 / QA6 / QA7 阶段总汇。 |
| `reports/final_delivery_checklist.md` | 最终交付清单。 |
| `reports/final_delivery_package_manifest.md` | 最终打包清单。 |
| `reports/final_delivery_package_tree.md` | 本文档，用于目录树说明。 |

可选补充：

| 路径 | 说明 |
| --- | --- |
| 无 | 该目录本身建议完整保留，无需再额外拆分。 |

### 2.2 `data/`

该目录是 QA1 的核心数据层，建议完整保留。

必须带走：

| 路径 | 说明 |
| --- | --- |
| `data/rules_v2.json` | 规则主配置。 |
| `data/keyword_weights.json` | 关键字权重配置。 |
| `data/sensor_mapping.json` | 传感器映射配置。 |
| `data/conflict_rules.json` | 冲突规则配置。 |
| `data/questionnaire.json` | 问卷配置。 |
| `data/device_models.json` | 设备型号配置。 |
| `data/confidence_model.json` | 置信度模型配置。 |
| `data/report_templates.json` | 报告模板配置。 |
| `data/cases/` | QA1 案例集目录。 |

可选补充：

| 路径 | 说明 |
| --- | --- |
| 无 | 若需要保留更完整的数据追溯链，可结合 `docs/` 一并留存。 |

### 2.3 `engine/`

该目录是 QA2 的诊断引擎源码层，建议完整保留。

必须带走：

| 路径 | 说明 |
| --- | --- |
| `engine/data_loader.py` | 数据加载入口。 |
| `engine/log_parser.py` | 日志解析逻辑。 |
| `engine/keyword_extractor.py` | 关键字提取逻辑。 |
| `engine/rule_matcher.py` | 规则匹配逻辑。 |
| `engine/conflict_resolver.py` | 冲突消解逻辑。 |
| `engine/confidence_calculator.py` | 置信度计算逻辑。 |
| `engine/report_generator.py` | 报告生成逻辑。 |
| `engine/diagnosis_engine.py` | 引擎主流程编排。 |
| `engine/__init__.py` | 包初始化文件。 |

可选补充：

| 路径 | 说明 |
| --- | --- |
| `engine/__pycache__/` | 不建议纳入正式包，仅在本地调试时可见。 |

### 2.4 `server/`

该目录是 QA3 的后端源码层，建议完整保留源码与包初始化文件。

必须带走：

| 路径 | 说明 |
| --- | --- |
| `server/main.py` | FastAPI 应用入口。 |
| `server/config.py` | 后端配置与环境变量读取。 |
| `server/database.py` | SQLite 连接与持久化层。 |
| `server/helpers.py` | 后端辅助函数。 |
| `server/models.py` | 数据模型定义。 |
| `server/routes/diagnose.py` | 诊断相关路由。 |
| `server/routes/report.py` | 报告相关路由。 |
| `server/routes/history.py` | 历史记录相关路由。 |
| `server/routes/__init__.py` | 路由包初始化文件。 |
| `server/services/ocr_service.py` | OCR 服务实现，当前直连 PaddleOCR。 |
| `server/services/__init__.py` | 服务包初始化文件。 |
| `server/__init__.py` | 后端包初始化文件。 |

可选补充：

| 路径 | 说明 |
| --- | --- |
| `server/app.db` | SQLite 验证痕迹，可保留为核对样本，但不是核心源码。 |
| `server/__pycache__/` | 不建议纳入正式包。 |
| `server/routes/__pycache__/` | 不建议纳入正式包。 |
| `server/services/__pycache__/` | 不建议纳入正式包。 |

### 2.5 `frontend/`

该目录是 QA4 的前端源码层，建议保留源码、入口文件与依赖清单。

必须带走：

| 路径 | 说明 |
| --- | --- |
| `frontend/src/App.jsx` | 前端主应用入口。 |
| `frontend/src/api.js` | 前端 API 封装。 |
| `frontend/src/main.jsx` | React 挂载入口。 |
| `frontend/src/storage.js` | 本地存储与状态持久化辅助。 |
| `frontend/src/styles.css` | 前端样式文件。 |
| `frontend/index.html` | 页面 HTML 入口。 |
| `frontend/package.json` | 前端依赖与脚本定义。 |
| `frontend/package-lock.json` | 前端依赖锁定文件。 |

可选补充：

| 路径 | 说明 |
| --- | --- |
| `frontend/dist/` | 前端构建产物，适合演示或静态核对。 |
| `frontend/node_modules/` | 不建议纳入正式包，依赖可由锁文件重建。 |
| `frontend/node_modules/.vite/` | 本地缓存，不建议纳入正式包。 |

### 2.6 `scripts/`

该目录建议保留与交付链路直接相关的脚本。

必须带走：

| 路径 | 说明 |
| --- | --- |
| `scripts/convert_excel_to_json.py` | Excel 转 JSON 的数据转换脚本。 |

可选补充：

| 路径 | 说明 |
| --- | --- |
| `scripts/__pycache__/` | 不建议纳入正式包。 |

### 2.7 `tests/`

该目录建议保留 QA1、QA2、QA3 的自动化测试与回归样本。

必须带走：

| 路径 | 说明 |
| --- | --- |
| `tests/conftest.py` | 测试环境准备。 |
| `tests/qa_data_validation.py` | QA1 自动化校验脚本。 |
| `tests/test_confidence.py` | 置信度测试。 |
| `tests/test_conflict_resolver.py` | 冲突消解测试。 |
| `tests/test_engine_boundaries.py` | 引擎边界测试。 |
| `tests/test_engine_e2e.py` | 引擎端到端测试。 |
| `tests/test_keyword_extractor.py` | 关键字提取测试。 |
| `tests/test_log_parser.py` | 日志解析测试。 |
| `tests/test_rule_matcher.py` | 规则匹配测试。 |
| `tests/test_api_backend.py` | QA3 后端验证测试。 |
| `tests/gold_test_set.json` | QA2 Gold Test 数据集。 |

可选补充：

| 路径 | 说明 |
| --- | --- |
| `tests/tmp_api_backend.db` | QA3 临时验证数据库。 |
| `tests/tmp_api_backend_history_debug.db` | QA3 历史接口调试数据库。 |
| `tests/tmp_api_backend_qa3.db` | QA3 独立验证数据库。 |
| `tests/__pycache__/` | 不建议纳入正式包。 |

### 2.8 根目录文件

必须带走：

| 路径 | 说明 |
| --- | --- |
| `diagnose.py` | 命令行诊断入口。 |

可选补充：

| 路径 | 说明 |
| --- | --- |
| 无 | 当前仓库中未见其他必须放在根目录的交付文件。 |

## 3. 不建议纳入最终交付包

以下内容属于本地构建产物、解释器缓存、可重建依赖目录或临时验证痕迹，不建议作为正式交付包主体。

| 类型 | 示例路径 | 说明 |
| --- | --- | --- |
| 不建议 | `frontend/node_modules/` | 前端依赖安装目录，体积大，可由锁文件重建。 |
| 不建议 | `frontend/node_modules/.vite/` | Vite 本地缓存与中间产物。 |
| 不建议 | `frontend/node_modules/.package-lock.json` | 安装过程内部文件，不是项目主交付物。 |
| 不建议 | `engine/__pycache__/` | Python 字节码缓存。 |
| 不建议 | `server/__pycache__/` | Python 字节码缓存。 |
| 不建议 | `server/routes/__pycache__/` | Python 字节码缓存。 |
| 不建议 | `server/services/__pycache__/` | Python 字节码缓存。 |
| 不建议 | `tests/__pycache__/` | Python 字节码缓存。 |
| 不建议 | `scripts/__pycache__/` | Python 字节码缓存。 |
| 不建议 | `*.pyc` | 运行时缓存字节码。 |

## 4. 可直接使用的目录树示例

以下示例适合按“核心包 + 可选补充”的方式直接拷贝归档。

```text
final_delivery_package/
├─ reports/
│  ├─ qa1_data_review_report.md
│  ├─ qa1_delivery_summary.md
│  ├─ qa2_engine_review_report.md
│  ├─ qa3_api_review_report.md
│  ├─ qa4_frontend_review_report.md
│  ├─ qa_overall_summary.md
│  ├─ final_delivery_checklist.md
│  ├─ final_delivery_package_manifest.md
│  └─ final_delivery_package_tree.md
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
│  ├─ __init__.py
│  ├─ data_loader.py
│  ├─ log_parser.py
│  ├─ keyword_extractor.py
│  ├─ rule_matcher.py
│  ├─ conflict_resolver.py
│  ├─ confidence_calculator.py
│  ├─ report_generator.py
│  └─ diagnosis_engine.py
├─ server/
│  ├─ __init__.py
│  ├─ main.py
│  ├─ config.py
│  ├─ database.py
│  ├─ helpers.py
│  ├─ models.py
│  ├─ routes/
│  │  ├─ __init__.py
│  │  ├─ diagnose.py
│  │  ├─ report.py
│  │  └─ history.py
│  └─ services/
│     ├─ __init__.py
│     └─ ocr_service.py
├─ frontend/
│  ├─ src/
│  │  ├─ App.jsx
│  │  ├─ api.js
│  │  ├─ main.jsx
│  │  ├─ storage.js
│  │  └─ styles.css
│  ├─ index.html
│  ├─ package.json
│  └─ package-lock.json
├─ scripts/
│  └─ convert_excel_to_json.py
├─ tests/
│  ├─ conftest.py
│  ├─ qa_data_validation.py
│  ├─ test_confidence.py
│  ├─ test_conflict_resolver.py
│  ├─ test_engine_boundaries.py
│  ├─ test_engine_e2e.py
│  ├─ test_keyword_extractor.py
│  ├─ test_log_parser.py
│  ├─ test_rule_matcher.py
│  ├─ test_api_backend.py
│  └─ gold_test_set.json
├─ diagnose.py
└─ optional_refs/
   ├─ docs/
   ├─ frontend/dist/
   ├─ server/app.db
   └─ tests/tmp_*.db
```

说明：

- 上述 `optional_refs/` 仅用于扩展归档示意，不是主交付包的必备层级。
- 如果交付目标是“最小可验证包”，可以只保留 `reports/`、`data/`、`engine/`、`server/`、`frontend/`、`scripts/`、`tests/` 和 `diagnose.py`。
- 如果交付目标是“完整留档包”，可再并入 `docs/` 和前端构建产物，但建议与核心交付物分层摆放。

## 5. 最终核对清单

交付前建议按以下项目逐项核对：

- `reports/` 中的 QA1、QA2、QA3、QA4、QA5、QA6、QA7 正式报告已全部纳入。
- `reports/qa_overall_summary.md` 已纳入，并能对应四个阶段的最终 PASS 结论。
- `reports/final_delivery_checklist.md`、`reports/final_delivery_package_manifest.md` 与本文档均已纳入。
- `data/` 中的规则、权重、映射、问卷、机型、置信度与模板文件已纳入。
- `data/cases/` 已纳入，且未遗漏核心案例目录。
- `engine/` 中的诊断引擎源码已纳入。
- `server/` 中的后端入口、路由、服务、配置、模型与初始化文件已纳入。
- `frontend/` 中的前端源码、HTML 入口、`package.json` 与 `package-lock.json` 已纳入。
- `scripts/convert_excel_to_json.py` 已纳入。
- `tests/` 中的自动化测试、`gold_test_set.json` 与后端验证脚本已纳入。
- `diagnose.py` 已纳入，且可作为本地复核入口。
- 已明确排除 `frontend/node_modules/`、`__pycache__/`、`*.pyc` 等缓存或重建型目录。
- 若采用扩展归档，`docs/`、`frontend/dist/` 与临时数据库已按“可选补充”方式单独标注，不与核心交付物混淆。

## 6. 已知不一致或风险提示

以下事项不影响目录树整理结论，但建议在交付备注中保留：

- QA3 的历史接口当前依赖 `X-User-Token` 或 `user_token`，若对外说明仍沿用“匿名历史访问”的旧口径，建议同步修正。
- `server/app.db` 与 `tests/tmp_*.db` 只能视为验证痕迹，不建议作为唯一正式数据源。
- `frontend/src/App.jsx` 在验证材料中已被指出仍然偏大，功能虽已通过验证，但后续维护存在拆分收益空间。

