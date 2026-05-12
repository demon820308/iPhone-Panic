# Prompt: API 后端服务开发

## 你的角色
你是一个 Python 后端工程师。你的任务是用 FastAPI 将已有的诊断引擎包装为 REST API 服务，增加数据库持久化和 OCR 集成。

## 前置依赖
- `engine/` 目录下已有完整的诊断引擎（DiagnosisEngine 类）
- `data/` 目录下已有所有 JSON 数据文件
- 引擎入口：`from engine.diagnosis_engine import DiagnosisEngine`
- 引擎用法：`engine = DiagnosisEngine(); result = engine.diagnose(raw_text)`

## 技术栈
- FastAPI + Uvicorn
- SQLite + SQLAlchemy（ORM）
- python-multipart（文件上传）
- httpx（调用 OCR API）
- 本地运行：`uvicorn server.main:app --reload --port 8000`

## 需要实现的 API

### 1. POST `/api/v1/diagnose` — 文本诊断

Request:
```json
{"raw_text": "panic日志文本", "device_model": "iPhone 13 Pro(可选)", "ios_version": "18.1(可选)"}
```

处理：调用 `engine.diagnose(raw_text)` → 将结果存入数据库 → 返回响应

Response:
```json
{
  "diagnosis_id": "uuid",
  "log_type": "panic-full",
  "parsed_device": "iPhone14,2",
  "parsed_ios": "18.1",
  "category": "传感器/热管理",
  "primary_suspect": "尾插/充电口排线",
  "secondary_suspect": "底部麦克风排线",
  "confidence": {"score": 82, "label": "高", "evidence_level": "A"},
  "matched_keywords": ["thermalmonitord", "Missing sensor(s)", "PRS0"],
  "matched_rule_id": "V2-R0010",
  "free_report": "报告文本...",
  "need_questionnaire": true,
  "suggested_questions": ["是否固定约3分钟重启？"],
  "has_conflict": false
}
```

### 2. POST `/api/v1/diagnose/image` — 截图 OCR 诊断

Request: multipart/form-data, field `image` (JPEG/PNG, max 10MB)

处理：接收图片 → 调用 OCR 服务获取文字 → 调用 engine.diagnose(ocr_text) → 存库返回

Response: 同上，额外增加 `ocr_text` 和 `ocr_confidence` 字段

### 3. POST `/api/v1/diagnose/file` — 文件诊断

Request: multipart/form-data, field `file` (.ips/.txt, max 5MB)

处理：读取文件文本 → 调用 engine.diagnose(text)

### 4. POST `/api/v1/diagnose/{id}/questionnaire` — 补充问诊

Request:
```json
{"answers": {"Q001": true, "Q003": true, "Q004": "换过尾插"}}
```

处理：从数据库取出原诊断 → 用 questionnaire 参数重新调用 engine.diagnose() → 更新数据库 → 返回更新后结果

### 5. GET `/api/v1/report/{id}` — 免费报告
### 6. GET `/api/v1/report/{id}/full` — 完整报告（检查 is_paid）
### 7. GET `/api/v1/report/{id}/tech` — 维修师傅版

### 8. POST `/api/v1/report/{id}/feedback` — 维修反馈

Request:
```json
{"actual_result": "更换尾插后解决", "recurrence": false, "technician_notes": "座子腐蚀"}
```

### 9. GET `/api/v1/history` — 历史记录列表

支持查询参数：`?device_model=xxx&category=xxx&limit=20&offset=0`

## 数据库表（SQLite）

```sql
CREATE TABLE diagnoses (
    id TEXT PRIMARY KEY,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    raw_input TEXT NOT NULL,
    input_type TEXT NOT NULL,  -- "text"|"image"|"file"
    ocr_text TEXT,
    log_type TEXT,
    device_model TEXT,
    ios_version TEXT,
    matched_rules TEXT,        -- JSON string
    category TEXT,
    primary_suspect TEXT,
    confidence_score INTEGER,
    confidence_label TEXT,
    evidence_level TEXT,
    report_free TEXT,
    report_full TEXT,
    report_tech TEXT,
    questionnaire_answers TEXT, -- JSON string
    is_paid BOOLEAN DEFAULT FALSE,
    user_token TEXT
);

CREATE TABLE feedbacks (
    id TEXT PRIMARY KEY,
    diagnosis_id TEXT REFERENCES diagnoses(id),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    actual_result TEXT,
    recurrence BOOLEAN,
    technician_notes TEXT
);
```

## OCR 集成

创建 `server/services/ocr_service.py`，封装第三方 OCR 调用：

```python
async def ocr_recognize(image_bytes: bytes) -> tuple[str, float]:
    """调用腾讯云/百度 OCR API，返回 (识别文字, 整体置信度)"""
```

- 直接实现 PaddleOCR 版本，图片 OCR 依赖安装后即可联调
- OCR API 密钥通过环境变量 `OCR_API_KEY` / `OCR_SECRET_KEY` 配置
- 推荐腾讯云 GeneralBasicOCR（1000次/月免费）

## CORS 配置

```python
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])
```

## 错误处理

统一错误格式：
```json
{"error": {"code": "INVALID_LOG_FORMAT", "message": "无法识别日志类型"}}
```

错误码：INVALID_LOG_FORMAT / OCR_FAILED / DIAGNOSIS_NOT_FOUND / PAYMENT_REQUIRED / FILE_TOO_LARGE

## 目录结构

```
server/
├── main.py                 # FastAPI app 入口
├── config.py               # 配置（数据库路径、OCR密钥等）
├── database.py             # SQLAlchemy 引擎和 session
├── models.py               # ORM 模型
├── routes/
│   ├── diagnose.py         # 诊断相关接口
│   ├── report.py           # 报告相关接口
│   └── history.py          # 历史记录接口
└── services/
    └── ocr_service.py      # OCR 封装
```

## 验收标准

1. `pip install fastapi uvicorn sqlalchemy python-multipart httpx` 后 `uvicorn server.main:app --reload` 启动无报错
2. 访问 `http://localhost:8000/docs` 可看到 Swagger 文档
3. 用 curl 或 Postman 调用 `POST /api/v1/diagnose` 传入日志文本，返回正确诊断结果
4. 诊断结果已持久化到 SQLite
5. `GET /api/v1/history` 能返回历史记录
