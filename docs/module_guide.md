# 模块结构说明

更新时间：2026-05-11

这份文档面向新接手的开发或维护人员，帮助快速理解仓库结构、模块职责和主要数据流。

## 1. 顶层结构

### `engine/`

诊断引擎核心，负责：

- 日志解析
- 关键词抽取
- 规则匹配
- 冲突消解
- 置信度计算
- 报告生成
- LLM 集成

重点文件：

- `log_parser.py`：提取型号、系统版本、panicString、kernel 等基础信息
- `rule_matcher.py`：规则命中判断
- `diagnosis_engine.py`：诊断编排主入口
- `report_generator.py`：模板报告生成
- `llm_service.py`：LLM 报告与 AI 兜底能力
- `device_names.py`：机型内部标识到可读型号的映射

### `server/`

FastAPI 后端，负责：

- 路由与接口
- 数据库访问
- 身份与权限
- OCR 服务接入
- 配置读取

重点模块：

- `main.py`：应用入口
- `config.py`：运行时配置、LLM/OCR/数据路径等
- `database.py`：SQLite 表结构和 CRUD
- `routes/diagnose.py`：首轮诊断、问诊、图片 OCR job
- `routes/report.py`：报告查询、完整报告、技师报告、反馈
- `routes/history.py`：历史记录
- `routes/auth.py`：验证码登录
- `routes/admin.py`：后台管理
- `routes/settings.py`：LLM / Tavily 设置

### `frontend/`

React + Vite 前端，负责：

- 用户端 WebApp
- 会员与历史页
- 管理后台 UI

重点模块：

- `src/App.jsx`：主页面与大部分用户端流程
- `src/api.js`：前端 API 封装
- `src/storage.js`：本地存储、token、诊断缓存
- `src/deviceNames.js`：前端机型映射
- `src/admin/`：后台页面

### `data/`

规则与静态数据：

- `rules_v2.json`
- `keyword_weights.json`
- `sensor_mapping.json`
- `conflict_rules.json`
- `questionnaire.json`
- `device_models.json`
- `confidence_model.json`
- `report_templates.json`
- `cases/`

### `tests/`

自动化测试与 QA 校验：

- API
- 引擎
- AI 集成
- 会员系统
- 管理后台
- 数据校验

### `reports/`

历史 QA 报告和交付材料，主要是“验收证据”和“交付口径”。

## 2. 主数据流

### 首轮诊断

用户从以下入口发起诊断：

- 粘贴文本
- 上传 `.ips` / `.txt`
- 上传图片

后端流程大致为：

1. 读取原始输入
2. 图片场景先经过 OCR
3. `log_parser` 提取关键信息
4. 规则引擎完成分类、怀疑对象和置信度计算
5. 生成首轮报告
6. 落库并返回前端

当前产品规则下：

- 首轮 `Start Diagnosis` 不让 AI 参与
- 首轮更偏“规则引擎初筛”

### 问诊补充

问诊提交后，系统会：

1. 合并问诊答案
2. 更新诊断记录
3. 生成后续报告
4. 在允许条件下可使用 AI

### 报告查看

当前报告分三类：

- 免费报告
- 完整报告
- 技师报告

完整报告和技师报告会受权限、会员或付费状态控制。

## 3. 关键边界

### 引擎 vs 后端

- `engine/` 负责“怎么判断”
- `server/` 负责“怎么对外提供能力、怎么存、怎么鉴权”

### 后端 vs 前端

- `server/` 决定数据结构和权限
- `frontend/` 决定展示、流程和交互体验

### QA 报告 vs 当前实现

- `reports/` 是当前阶段的验收记录
- 业务真实行为仍以代码实现为准
- 但如果口径不同，优先检查是不是文档过期，而不是直接推翻已有 QA 结论

## 4. 当前维护时最值得注意的地方

- `frontend/src/App.jsx` 体量较大，改动时要小心回归
- `server/database.py` 承载了不少兼容逻辑，修改字段前先看测试
- `engine/log_parser.py` 是很多“看起来像前端问题”的真正根因位置
- `engine/llm_service.py` 和 `server/config.py` 会同时影响 AI 是否可用
- `data/` 中的规则文件改动会直接影响诊断结果，应配合测试和 QA 意识修改
